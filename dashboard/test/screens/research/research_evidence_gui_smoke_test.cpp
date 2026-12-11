// Offscreen GUI smoke for what round 11n added to the Runs tab. A small
// in-process fake control server serves the *_v2 / run_* fixtures (real server
// replies on a scratch copy of a few run folders), so the widgets are driven
// through the same client path as in the app: noise chips and filters, the
// no-colour rule for deltas inside the noise floor, the significance and
// diagnostics panels, slot badges and the slot warning, per-slot queue rows,
// the launch flags, tiles for every seed, deleted images, and recovery of the
// queue watcher from a request that never answers.

#include <QApplication>
#include <QBuffer>
#include <QCheckBox>
#include <QComboBox>
#include <QElapsedTimer>
#include <QFile>
#include <QHash>
#include <QImage>
#include <QTableWidget>
#include <QTcpServer>
#include <QTcpSocket>
#include <QUrl>

#include <cstdlib>
#include <functional>
#include <iostream>
#include <set>
#include <string>
#include <vector>

#include "support/isolated_settings.hpp"
#include "screens/research/research_insights_panels.hpp"
#include "screens/research/research_net.hpp"
#include "screens/research/research_runs_panel.hpp"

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

  std::set<QString> hang;  // paths that are read and never answered
  std::vector<std::pair<QString, QByteArray>> posts;
  int lock_requests = 0;

 private:
  void on_data(QTcpSocket* s) {
    // A copy, not a reference into the hash: writing the reply can re-enter this slot.
    pending_[s] += s->readAll();
    const QByteArray buf = pending_.value(s);
    const int hdr_end = buf.indexOf("\r\n\r\n");
    if (hdr_end < 0) return;
    const QList<QByteArray> lines = buf.left(hdr_end).split('\n');
    int content_length = 0;
    for (const auto& l : lines) {
      if (l.toLower().startsWith("content-length:")) content_length = l.mid(15).trimmed().toInt();
    }
    if (buf.size() < hdr_end + 4 + content_length) return;
    const QList<QByteArray> first = lines.value(0).trimmed().split(' ');
    const QByteArray method = first.value(0);
    const QString path = QUrl(QString::fromUtf8(first.value(1))).path();
    const QByteArray body = buf.mid(hdr_end + 4, content_length);
    pending_.remove(s);
    if (path == "/research/gpu-lock") ++lock_requests;
    if (hang.count(path)) return;  // keep the socket open and say nothing
    int status = 200;
    QByteArray type = "application/json";
    const QByteArray reply = route(method, path, body, status, type);
    s->write("HTTP/1.1 " + QByteArray::number(status) + " X\r\nContent-Type: " + type + "\r\nContent-Length: " +
             QByteArray::number(reply.size()) + "\r\nConnection: close\r\n\r\n" + reply);
    s->flush();
    s->disconnectFromHost();
  }

  QByteArray route(const QByteArray& method, const QString& p, const QByteArray& body, int& status,
                   QByteArray& type) {
    if (method == "POST") {
      posts.emplace_back(p, body);
      status = 202;
      if (p == "/research/runs/sweep") return "{\"jobs\":[{\"id\":\"s1\",\"status\":\"queued\",\"name\":\"_agent_claude_fl_1\"}]}";
      return "{\"job\":{\"id\":\"j1\",\"status\":\"done\",\"name\":\"_agent_claude_fl\",\"log_tail\":[]}}";
    }
    if (p == "/research/runs") return fixture("runs_v2.json");
    if (p == "/research/runs/lineage") return fixture("lineage_v2.json");
    if (p == "/research/runs/jobs") return fixture("jobs_slots.json");
    if (p == "/research/gpu-lock") return fixture("gpu_lock_slots.json");
    if (p == "/research/comfy/queue") return fixture("comfy_queue.json");
    if (p.startsWith("/research/runs/jobs/")) {
      return "{\"job\":{\"id\":\"j1\",\"status\":\"done\",\"name\":\"_agent_claude_fl\",\"log_tail\":[]}}";
    }
    if (p.endsWith("/image")) {
      type = "image/png";
      return png_;
    }
    if (method == "PUT") return body;
    static const QHash<QString, QString> details = {
        {"_agent_claude_c3_d4a_d5a", "run_c3_deleted_image.json"},
        {"_agent_claude_g_cfg30", "run_g_cfg30_mixed.json"},
        {"_agent_claude_g_steps36", "run_g_steps36_real.json"},
        {"_agent_lab3_slotdemo_warn", "run_slot_warn.json"},
        {"_agent_lab3_slotdemo_ctl", "run_slot_rebased.json"},
        {"_agent_lab3_slotdemo_same", "run_slot_same.json"},
        {"_agent_x2_c4a_s4", "run_other_seeds.json"},
    };
    const QString name = QUrl::fromPercentEncoding(p.mid(QStringLiteral("/research/runs/").size()).toUtf8());
    if (details.contains(name)) return fixture(details.value(name));
    status = 404;
    return "{\"error\":\"not found\"}";
  }

  QTcpServer server_;
  QHash<QTcpSocket*, QByteArray> pending_;
  QByteArray png_;
};

int row_of(QTableWidget* table, const QString& text) {
  for (int r = 0; r < table->rowCount(); ++r) {
    if (table->item(r, 0) && table->item(r, 0)->text().contains(text)) return r;
  }
  return -1;
}

bool is_tone(const QTableWidgetItem* item) {
  // Win/loss colours are set as an explicit foreground brush; an uncoloured cell has none.
  return item && item->foreground().style() != Qt::NoBrush;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  FakeControl fake;
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url(fake.url().toStdString()).url, {}});
  ResearchClient client;
  client.set_api_client(&api);
  RunsPanel panel(&client);
  panel.resize(1700, 1000);
  panel.show();
  panel.reload();
  expect(wait_until([&] { return panel.runs().size() == 10 && panel.lineage_nodes().size() == 10; }),
         "runs and lineage loaded");

  // --- 1. noise chips, filter, and no colour inside the noise floor ---------------
  QTableWidget* table = panel.run_table();
  expect(table->columnCount() == 10 && table->horizontalHeaderItem(RunsPanel::NoiseColumn)->text() == "Noise" &&
             table->horizontalHeaderItem(RunsPanel::SlotColumn)->text() == "Slot",
         "run table has Noise and Slot columns");
  const int cfg30 = row_of(table, "_agent_claude_g_cfg30");
  const int c3 = row_of(table, "_agent_claude_c3_d4a_d5a");
  const int steps = row_of(table, "_agent_claude_g_steps36");
  const int warn = row_of(table, "_agent_lab3_slotdemo_warn");
  const int ctl = row_of(table, "_agent_lab3_slotdemo_ctl");
  expect(cfg30 >= 0 && c3 >= 0 && steps >= 0 && warn >= 0 && ctl >= 0, "fixture rows listed");
  expect(table->item(cfg30, RunsPanel::NoiseColumn)->text() == "mixed" &&
             table->item(c3, RunsPanel::NoiseColumn)->text() == "noise" &&
             table->item(steps, RunsPanel::NoiseColumn)->text() == "real" &&
             table->item(warn, RunsPanel::NoiseColumn)->text() == QString::fromUtf8("–"),
         "noise chip per row");
  expect(table->item(cfg30, RunsPanel::NoiseColumn)->toolTip().contains("real on EVAL"), "chip tooltip");
  expect(!is_tone(table->item(cfg30, 3)) && is_tone(table->item(cfg30, 4)),
         "g_cfg30: DEV (within noise) not coloured, EVAL (real) coloured");
  expect(table->item(cfg30, 4)->foreground().color().green() > table->item(cfg30, 4)->foreground().color().red(),
         "the real EVAL gain is green");
  expect(!is_tone(table->item(c3, 3)) && !is_tone(table->item(c3, 4)),
         "c3: positive deltas inside the noise floor are not green");
  expect(is_tone(table->item(steps, 3)) &&
             table->item(steps, 3)->foreground().color().red() > table->item(steps, 3)->foreground().color().green(),
         "g_steps36: a real loss is red");
  expect(is_tone(table->item(warn, 3)), "a run that was never analysed keeps its sign colour");

  QComboBox* sig = panel.sig_filter();
  sig->setCurrentIndex(sig->findData("real"));
  expect(panel.visible_runs().size() == 2 && table->rowCount() == 2, "filter: real");
  sig->setCurrentIndex(sig->findData("(none)"));
  expect(panel.visible_runs().size() == 3, "filter: not analysed");
  sig->setCurrentIndex(0);
  expect(panel.visible_runs().size() == 10, "filter cleared");

  // Slot badge and warning in the list.
  expect(table->item(warn, RunsPanel::SlotColumn)->text() == QString::fromUtf8("0 ⚠") &&
             table->item(warn, 7)->text() == QString::fromUtf8("⚠") &&
             table->item(warn, 7)->toolTip().contains("different slot"),
         "slot mismatch flagged in the list");
  expect(table->item(ctl, RunsPanel::SlotColumn)->text() == "0 rebased" &&
             table->item(c3, RunsPanel::SlotColumn)->text() == QString::fromUtf8("–"),
         "rebased and unknown slot cells");

  // Leaderboard: chip, filter, noise-aware delta colours.
  LeaderboardView* lb = panel.leaderboard_view();
  panel.show_side_view(RunsPanel::LeaderboardSide);
  expect(lb->table()->columnCount() == static_cast<int>(BoardColumn::Count), "board columns");
  int lb_cfg30 = -1;
  for (int r = 0; r < lb->table()->rowCount(); ++r) {
    if (lb->visible_rows()[static_cast<size_t>(r)].name == "_agent_claude_g_cfg30") lb_cfg30 = r;
  }
  expect(lb_cfg30 >= 0 && lb->table()->item(lb_cfg30, static_cast<int>(BoardColumn::Sig))->text() == "mixed",
         "board noise chip");
  expect(!is_tone(lb->table()->item(lb_cfg30, static_cast<int>(BoardColumn::DevDelta))) &&
             is_tone(lb->table()->item(lb_cfg30, static_cast<int>(BoardColumn::EvalDelta))),
         "board: Δ DEV within noise not coloured, Δ EVAL coloured");
  LeaderboardFilter bf;
  bf.sig = "noise";
  lb->set_filter(bf);
  expect(lb->visible_rows().size() == 3, "board filter: noise");
  lb->set_filter(LeaderboardFilter{});
  panel.show_side_view(RunsPanel::ListView);

  // --- run detail: significance, diagnostics, deleted image ------------------------
  panel.select_run("_agent_claude_c3_d4a_d5a");
  expect(wait_until([&] { return panel.detail().name == "_agent_claude_c3_d4a_d5a"; }), "c3 detail loaded");
  const QString c3_sig = panel.significance_text();
  expect(c3_sig.contains("Within noise on DEV and EVAL") && c3_sig.contains("DEV within noise: +0.0041 [95% CI") &&
             c3_sig.contains("one shot (dev4) carries 78% of this"),
         "plain-language significance: " + c3_sig.toStdString());
  QTableWidget* st = panel.significance_table();
  expect(!st->isHidden() && st->rowCount() == 5 && st->item(0, 0)->text() == "+0.0041" &&
             st->item(0, 1)->text() == "[0.0000, +0.0104]",
         "each delta with its interval");
  bool coloured = false;
  for (int r = 0; r < st->rowCount(); ++r) coloured = coloured || is_tone(st->item(r, 0)) || is_tone(st->item(r, 2));
  QTableWidget* mt = panel.metrics_table();
  for (int r = 0; r < mt->rowCount(); ++r) coloured = coloured || is_tone(mt->item(r, 2)) || is_tone(mt->item(r, 5));
  expect(!coloured, "c3: no delta is coloured as a win or a loss, in either table");
  expect(panel.alerts_text().contains("1 image is missing from this run: dev3_gym_s202.png") &&
             panel.alerts_text().contains("scores cover 16 images but the folder holds 15"),
         "deleted image and score coverage are stated: " + panel.alerts_text().toStdString());
  expect(panel.tile_placeholders().filter("deleted").size() == 1, "the deleted image's tile says so");
  expect(panel.meta_text().contains("resolved through the journal"), "base_via journal is shown");
  QTableWidget* dt = panel.diagnostics_table();
  expect(dt->isVisible() && dt->rowCount() >= 10 && dt->verticalHeaderItem(0)->text() == "CSD style",
         "diagnostics panel");
  int gram = -1;
  for (int r = 0; r < dt->rowCount(); ++r) {
    if (dt->verticalHeaderItem(r)->text() == "Gram (set)") gram = r;
  }
  expect(gram >= 0 && dt->item(gram, 0)->text().contains("lower"), "Gram is lower-is-better");

  panel.select_run("_agent_claude_g_cfg30");
  expect(wait_until([&] { return panel.detail().name == "_agent_claude_g_cfg30"; }), "g_cfg30 detail");
  expect(panel.significance_text().contains("Real on EVAL, within noise on DEV") &&
             panel.significance_text().contains("one shot (dev3) carries 57% of this"),
         "mixed run in plain language");
  expect(!is_tone(panel.metrics_table()->item(0, 2)) && is_tone(panel.metrics_table()->item(0, 5)),
         "metrics: Δ DEV not coloured, Δ EVAL coloured");
  expect(!is_tone(panel.significance_table()->item(0, 0)) && is_tone(panel.significance_table()->item(0, 2)),
         "significance table follows the same rule");
  expect(panel.alerts_text().isEmpty(), "a complete same-slot run has no alert");

  // --- 3. slots in the detail -------------------------------------------------------
  panel.select_run("_agent_lab3_slotdemo_warn");
  expect(wait_until([&] { return panel.detail().name == "_agent_lab3_slotdemo_warn"; }), "slot warn detail");
  expect(panel.alerts_text().contains("Base from a different slot, not rebased"), "slot warning is visible");
  expect(panel.meta_text().contains("Rendered on slot 0 (cuda 0, dynamic)"), "slot badge in the header line");
  expect(panel.significance_text().contains("Not analysed"), "no significance.json says so");
  expect(!panel.diagnostics_table()->isVisible(), "no diagnostics panel without score_extra files");
  panel.select_run("_agent_lab3_slotdemo_ctl");
  expect(wait_until([&] { return panel.detail().name == "_agent_lab3_slotdemo_ctl"; }), "rebased detail");
  expect(!panel.alerts_text().contains("different slot") && panel.meta_text().contains("Rebased: compared against"),
         "a rebased run has a note, not a warning");
  bool has_delta = false;
  for (int r = 0; r < panel.diagnostics_table()->rowCount(); ++r) {
    has_delta = has_delta || panel.diagnostics_table()->item(r, 3)->text() != QString::fromUtf8("—");
  }
  expect(has_delta, "diagnostics show base → run deltas when summary.json has the pairs");

  // --- 4. every seed gets tiles and T1 boxes ---------------------------------------
  panel.select_run("_agent_x2_c4a_s4");
  expect(wait_until([&] { return panel.detail().name == "_agent_x2_c4a_s4"; }), "other-seeds detail");
  expect(panel.t1_checkbox_count() == 30, "an T1 box under each of the 30 new renders (seeds 303–606)");
  expect(panel.toggle_t1("dev1_cap_s606.png", true), "seed 606 can be ticked");
  expect(panel.tile_placeholders().filter("missing").size() == 3, "three gaps are marked missing");

  // --- 3. launcher flags ---------------------------------------------------------------
  panel.open_launch_dialog();
  LaunchDialog* dlg = panel.launch_dialog();
  expect(dlg && dlg->rebase_box() && dlg->extra_box() && !dlg->rebase_box()->isChecked() &&
             !dlg->extra_box()->isChecked(),
         "launch dialog has Rebase and Extra boxes, off by default");
  LaunchForm form;
  form.name = "fl";
  form.agent = "claude";
  form.base = "_agent_claude_c3_d4a_d5a";
  form.shots = "all";
  form.edit = "w['cfg']=3.0";
  dlg->set_form(form);
  dlg->submit();
  expect(wait_until([&] { return fake.posts.size() == 1; }), "plain launch posted");
  expect(!fake.posts[0].second.contains("rebase") && !fake.posts[0].second.contains("extra"),
         "unticked: the body is as before");
  panel.open_launch_dialog();
  form.name = "fl2";
  dlg->set_form(form);
  dlg->rebase_box()->setChecked(true);
  dlg->extra_box()->setChecked(true);
  expect(dlg->form().rebase && dlg->form().extra, "form reads the boxes");
  dlg->submit();
  expect(wait_until([&] { return fake.posts.size() == 2; }), "launch with flags posted");
  expect(fake.posts[1].first == "/research/runs" && fake.posts[1].second.contains("\"rebase\":true") &&
             fake.posts[1].second.contains("\"extra\":true"),
         "ticked: rebase and extra are sent");
  panel.open_launch_dialog();
  form.name = "fl3";
  form.edit = "w['cfg']={v}";
  dlg->set_form(form);
  dlg->rebase_box()->setChecked(true);
  dlg->extra_box()->setChecked(false);
  dlg->set_sweep(true);
  dlg->set_sweep_values("3.0, 3.5");
  dlg->submit();
  expect(wait_until([&] { return fake.posts.size() == 3; }), "sweep posted");
  expect(fake.posts[2].first == "/research/runs/sweep" && fake.posts[2].second.contains("\"rebase\":true") &&
             !fake.posts[2].second.contains("extra"),
         "sweep carries the ticked flag only");

  // --- 3. queue watcher: one row per slot --------------------------------------------
  QueueWatcher* qw = panel.queue_watcher();
  panel.show_side_view(RunsPanel::QueueSide);
  expect(wait_until([&] { return qw->slot_texts().size() == 3 && qw->jobs_table()->rowCount() == 3; }),
         "three slot rows and three jobs");
  expect(qw->slot_texts()[0] == "slot 0 (cuda 0): running demo_cfg35_a" &&
             qw->slot_texts()[1].contains("held, not by a job of this launcher") &&
             qw->slot_texts()[2] == "slot 2 (cuda 2): scoring demo_dd30_b",
         "per-slot lock and job");
  expect(qw->gpu_text() == QString::fromUtf8("3 slots: 3 busy, 0 free · 1 job waiting for a slot"),
         "slot summary: " + qw->gpu_text().toStdString());
  QTableWidget* jobs = qw->jobs_table();
  expect(jobs->columnCount() == 5 && jobs->horizontalHeaderItem(4)->text() == "Slot", "jobs have a Slot column");
  int running = -1;
  int waiting = -1;
  for (int r = 0; r < jobs->rowCount(); ++r) {
    if (jobs->item(r, 0)->text() == "_agent_claude_demo_cfg35_a") running = r;
    if (jobs->item(r, 1)->text() == "waiting for GPU") waiting = r;
  }
  expect(running >= 0 && jobs->item(running, 4)->text() == "0" &&
             jobs->item(running, 0)->toolTip().contains("rebase"),
         "the running job shows its slot and its flags");
  expect(waiting >= 0 && jobs->item(waiting, 4)->text() == QString::fromUtf8("–"), "a waiting job has no slot yet");

  // --- 4. a request that never answers does not stop the watcher ---------------------
  panel.show_side_view(RunsPanel::ListView);
  expect(wait_until([&] { return client.in_flight() == 0; }), "idle before the timeout test");
  client.set_transfer_timeout_ms(400);
  fake.hang.insert("/research/gpu-lock");
  bool got = false;
  HttpResult hung;
  client.get("/research/gpu-lock", &panel, [&](const HttpResult& r) {
    hung = r;
    got = true;
  });
  expect(wait_until([&] { return got; }, 4000), "a hung request ends at the transfer timeout");
  expect(!hung.ok && hung.status == 0 && hung.timed_out && hung.error.contains("did not answer"),
         "…with a plain timeout error: " + hung.error.toStdString());

  int rounds = 0;
  QObject::connect(qw, &QueueWatcher::polled, [&rounds]() { ++rounds; });
  panel.show_side_view(RunsPanel::QueueSide);  // polls at once; the lock request hangs
  expect(wait_until([&] { return rounds >= 1; }, 4000), "the round closes although one request hung");
  expect(qw->gpu_text().contains("did not answer"), "the slot row says the lock did not answer");
  expect(qw->jobs_table()->rowCount() == 3, "the other rows are still filled");
  fake.hang.clear();
  const int before = fake.lock_requests;
  expect(wait_until([&] { return fake.lock_requests > before && qw->slot_texts().size() == 3; }, 6000),
         "the next tick polls again and the slot rows come back");
  expect(qw->is_polling() && qw->abandoned_rounds() == 0, "still polling; no round had to be abandoned");

  // With no timeout at all the gate abandons the stuck round instead (max_skips = 2 ticks).
  client.set_transfer_timeout_ms(0);
  fake.hang.insert("/research/gpu-lock");
  const int rounds_before = rounds;
  qw->poll();
  expect(wait_until([&] { return fake.hang.count("/research/gpu-lock") && client.in_flight() >= 1; }, 3000),
         "a request is stuck");
  expect(wait_until([&] { return qw->abandoned_rounds() >= 1; }, 12000),
         "the stuck round is abandoned after a few ticks");
  fake.hang.clear();
  expect(wait_until([&] { return rounds > rounds_before; }, 6000), "and a later round completes");

  panel.show_side_view(RunsPanel::ListView);
  client.wait_for_decodes();
  QApplication::processEvents();
  std::cout << "research_evidence_gui_smoke_test: ALL PASS (" << g_checks << " checks)\n";
  return 0;
}
