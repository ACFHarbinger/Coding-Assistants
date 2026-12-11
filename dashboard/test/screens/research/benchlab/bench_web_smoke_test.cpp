// Offscreen smoke test for the Bench Lab web panel (Qt WebEngine). A fake control server
// serves dashboard/web/benchlab/* and the step-4/5 JSON fixtures (generated from the real
// control code); the test loads a page in WebPanel, waits for window.benchlabReady and
// checks what the page rendered, and that data requests carried the bearer header.
//
// Usage: bench_web_smoke_test [page.html]   (default analytics.html; lab.html for step 5;
//        insights/index.html walks the Insights pages: index -> flow (3 views) -> density -> compare)
// The Insights pages read /research/viz/<name>?range=..[&kind=..]; the fake server answers those
// from the committed synthetic fixtures in dashboard/web/benchlab/insights/fixtures/.
// Set RP_BENCH_SHOT_DIR to save a screenshot (QWidget::grab).

#include <QApplication>
#include <QBuffer>
#include <QImage>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPixmap>
#include <QScreen>
#include <QTcpServer>
#include <QTcpSocket>
#include <QUrl>
#include <QUrlQuery>

#include <algorithm>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "screens/research/benchlab/bench_web.hpp"
#include "support/isolated_settings.hpp"

using rp::dashboard::research::bench::WebPanel;

namespace {

int g_checks = 0;
void expect(bool cond, const std::string& msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

bool wait_until(const std::function<bool()>& pred, int ms) {
  QElapsedTimer t;
  t.start();
  while (!pred()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 30);
  }
  return true;
}

QByteArray read_file(const QString& path) {
  QFile f(path);
  return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
}

struct Seen {
  QString path;
  QByteArray auth;
  QString query;
};

// Contract names of the Insights data routes (/research/viz/<name>) and the kind each defaults to.
const QHash<QString, QString>& viz_default_kinds() {
  static const QHash<QString, QString> k{{"summary", ""},        {"flows", "tasks"},  {"network", ""},
                                         {"machines", ""},       {"activity", "bus"}, {"scores", ""},
                                         {"diverging", "playtests"}, {"radar", ""},   {"bubbles", "hpo"}};
  return k;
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
  }
  QString url() const { return QStringLiteral("http://127.0.0.1:%1").arg(server_.serverPort()); }
  std::vector<Seen> seen;
  int jobs_polls = 0;
  int images_served = 0;

 private:
  void on_data(QTcpSocket* s) {
    QByteArray& buf = pending_[s];
    buf += s->readAll();
    const int end = buf.indexOf("\r\n\r\n");
    if (end < 0) return;
    const QList<QByteArray> lines = buf.left(end).split('\n');
    pending_.remove(s);
    const QList<QByteArray> first = lines.value(0).trimmed().split(' ');
    const QUrl u(QString::fromUtf8(first.value(1)));
    QByteArray auth;
    for (const auto& l : lines) {
      if (l.toLower().startsWith("authorization:")) auth = l.mid(14).trimmed();
    }
    seen.push_back({u.path(), auth, u.query()});
    QByteArray type = "application/json";
    int status = 200;
    const QByteArray body = route(u, auth, status, type);
    s->write("HTTP/1.1 " + QByteArray::number(status) + " X\r\nContent-Type: " + type + "\r\nContent-Length: " +
             QByteArray::number(body.size()) + "\r\nConnection: close\r\n\r\n" + body);
    s->flush();
    s->disconnectFromHost();
  }

  QByteArray fixture(const QString& name) { return read_file(QStringLiteral(RP_BENCH_FIXTURE_DIR) + "/" + name); }

  QByteArray route(const QUrl& u, const QByteArray& auth, int& status, QByteArray& type) {
    const QString p = u.path();
    if (p.startsWith("/benchlab/")) {
      const QString rel = p.mid(10);
      if (rel.contains("..")) {
        status = 404;
        return "{}";
      }
      const QByteArray data = read_file(QStringLiteral(RP_BENCH_WEB_DIR) + "/" + rel);
      if (data.isEmpty()) {
        status = 404;
        return "{}";
      }
      type = rel.endsWith(".html")   ? "text/html; charset=utf-8"
             : rel.endsWith(".css")  ? "text/css"
             : rel.endsWith(".json") ? "application/json"
             : rel.endsWith(".svg")  ? "image/svg+xml"
                                     : "text/javascript";
      return data;
    }
    if (auth != "Bearer test-token") {  // data routes need the bearer, like the real server
      status = 401;
      return "{\"error\":\"unauthorized\"}";
    }
    if (p.startsWith("/research/viz/")) {  // Insights data routes, answered from the synthetic fixtures
      const QString name = p.mid(14);
      const QUrlQuery q(u);
      const QString range = q.hasQueryItem("range") ? q.queryItemValue("range") : QStringLiteral("all");
      static const QStringList kRanges{"1w", "1m", "3m", "1y", "all"};
      if (!viz_default_kinds().contains(name)) {
        status = 404;
        return "{\"error\":\"unknown viz\"}";
      }
      if (!kRanges.contains(range)) {
        status = 400;
        return "{\"error\":\"bad range\"}";
      }
      const QString kind = q.hasQueryItem("kind") ? q.queryItemValue("kind") : viz_default_kinds().value(name);
      const QByteArray data = read_file(QStringLiteral(RP_BENCH_WEB_DIR) + "/insights/fixtures/" + name +
                                        (kind.isEmpty() ? QString() : "-" + kind) + ".json");
      if (data.isEmpty()) {
        status = 400;
        return "{\"error\":\"bad kind\"}";
      }
      QJsonObject env = QJsonDocument::fromJson(data).object();
      env["range"] = range;  // echo the requested range like the real route does
      return QJsonDocument(env).toJson(QJsonDocument::Compact);
    }
    if (p == "/research/bench/analytics") {
      QJsonObject doc = QJsonDocument::fromJson(fixture("bench_analytics.json")).object();
      QJsonArray runs = doc.value("runs").toArray();
      for (int i = 0; i < runs.size(); ++i) {
        QJsonObject r = runs[i].toObject();
        const QString name = r.value("name").toString();
        if (name == "_agent_claude_bench_child") {
          r["significance"] = QJsonDocument::fromJson(
                                  "{\"base\":\"_agent_claude_bench_base\",\"sig\":\"real\",\"source\":\"significance.json\","
                                  "\"dev\":{\"delta\":0.04,\"ci95\":[0.02,0.06],\"floor95\":0.0128,\"z\":6.1,\"label\":\"real\","
                                  "\"shots_improved\":2,\"shots_worsened\":0,\"source\":\"significance.json\"}}")
                                  .object();
        } else if (name == "_agent_claude_bench_cfg4") {
          r["significance"] = QJsonDocument::fromJson(
                                  "{\"base\":\"_agent_claude_bench_base\",\"sig\":\"noise\",\"source\":\"paired_fallback\","
                                  "\"dev\":{\"delta\":0.004,\"ci95\":null,\"floor95\":0.0128,\"z\":0.61,\"label\":\"noise\","
                                  "\"source\":\"paired_fallback\"}}")
                                  .object();
        }
        runs[i] = r;
      }
      doc["runs"] = runs;
      doc["default_floors"] = QJsonObject{{"dev", 0.0128}, {"eval", 0.0167}};
      return QJsonDocument(doc).toJson(QJsonDocument::Compact);
    }
    if (p == "/research/bench/importance") {
      return "{\"metric\":\"composite_score\",\"score_key\":\"dev_t1\",\"kind\":\"all\",\"runs_considered\":3,"
             "\"params\":[{\"param\":\"cfg\",\"importance\":0.65,\"raw_score\":0.72,\"spearman\":-0.8,\"eta2\":0.64,"
             "\"direction\":-1,\"n\":3,\"min\":3.0,\"max\":5.0,\"best_value\":4.0,\"best_score\":0.74},"
             "{\"param\":\"steps\",\"importance\":0.35,\"raw_score\":0.39,\"spearman\":0.4,\"eta2\":0.38,"
             "\"direction\":1,\"n\":3,\"min\":4,\"max\":28,\"best_value\":28,\"best_score\":0.74}]}";
    }
    if (p == "/research/bench/compare") {
      return "{\"run_a\":\"_agent_claude_bench_child\",\"run_b\":\"_agent_claude_bench_base\",\"score_key\":\"dev_t1\","
             "\"available_keys\":[\"dev_t1\"],\"metrics\":[{\"metric\":\"composite_score\",\"a\":0.74,\"b\":0.70,"
             "\"delta\":0.04,\"floor95\":0.0128,\"label\":\"real\",\"lower_is_better\":false}],"
             "\"params\":{\"changed\":[{\"param\":\"cfg\",\"a\":4.0,\"b\":5.0,\"delta\":-1.0}],\"same\":[]},"
             "\"shots\":[{\"shot\":\"dev1_cap\",\"seed\":101,\"file_a\":\"dev1_cap_s101.png\","
             "\"file_b\":\"dev1_cap_s101.png\",\"deltas\":{\"dino_cos\":0.03}}],\"significance\":null}";
    }
    if (p == "/research/bench/embedding") return fixture("bench_embedding.json");
    if (p == "/research/bench/training") return fixture("bench_training_list.json");
    if (p == "/research/bench/training/demo_lora") return fixture("bench_training_demo.json");
    if (p == "/research/runs") return fixture("bench_runs.json");
    if (p == "/research/runs/lineage") return fixture("bench_lineage.json");
    if (p == "/research/runs/jobs") {
      ++jobs_polls;
      return fixture("bench_jobs.json");
    }
    if (p == "/research/gpu-lock") {
      return "{\"lock\":\"free\",\"slots\":[{\"index\":0,\"url\":\"http://127.0.0.1:8189\",\"cuda\":\"0\",\"lock\":\"held\"}]}";
    }
    if (p.startsWith("/research/bench/runs/")) {
      const QString rest = p.mid(21);
      if (rest.endsWith("/image")) {
        type = "image/png";
        QImage img(64, 36, QImage::Format_RGB32);
        img.fill(u.query().contains("kind=og") ? QColor(40, 90, 200) : QColor(200, 120, 90));
        QByteArray png;
        QBuffer buf(&png);
        buf.open(QIODevice::WriteOnly);
        img.save(&buf, "PNG");
        ++images_served;
        return png;
      }
      if (rest == "_agent_claude_bench_child") return fixture("bench_compare_child.json");
      return fixture("bench_compare_base.json");
    }
    status = 404;
    return "{\"error\":\"not found\"}";
  }

  QTcpServer server_;
  QHash<QTcpSocket*, QByteArray> pending_;
};

// Runs `script` and waits up to `ms` for its string result ("" on timeout). The result lands in
// shared state, so a late callback after a timeout cannot write to a dead stack frame.
QString js_sync(WebPanel* panel, const QString& script, int ms = 5000) {
  auto out = std::make_shared<QString>();
  auto done = std::make_shared<bool>(false);
  panel->run_js(script, [out, done](const QString& v) {
    *out = v;
    *done = true;
  });
  wait_until([&] { return *done; }, ms);
  return *out;
}

QJsonObject js_json(WebPanel* panel, const QString& script, int ms = 5000) {
  return QJsonDocument::fromJson(js_sync(panel, script, ms).toUtf8()).object();
}

int fixture_count(const QString& file, const QString& key) {
  const QByteArray data = read_file(QStringLiteral(RP_BENCH_WEB_DIR) + "/insights/fixtures/" + file);
  return QJsonDocument::fromJson(data).object().value(key).toArray().size();
}

// Waits until window.vizReady names `page` (a new document after a navigation) and returns it.
QJsonObject wait_viz_ready(WebPanel* panel, const QString& page, int ms) {
  QJsonObject got;
  wait_until([&] {
    const QJsonObject o = js_json(panel, "JSON.stringify(window.vizReady || null)", 1000);
    if (o.value("page").toString() != page) return false;
    got = o;
    return true;
  }, ms);
  return got;
}

bool saw_viz(const FakeControl& fake, const QString& name, const QString& query_part) {
  for (const auto& s : fake.seen) {
    if (s.path == "/research/viz/" + name && s.query.contains(query_part)) return true;
  }
  return false;
}

// Insights: index -> flow (sankey, network, machines) -> density -> compare (+ range pill), all
// through the real /research/viz/* routes of the fake server (never the page's ?fixtures=1 mode).
void check_insights(WebPanel* panel, FakeControl& fake) {
  const QJsonObject idx = wait_viz_ready(panel, "index", 45000);
  std::cout << "vizReady(index) = " << QJsonDocument(idx).toJson(QJsonDocument::Compact).toStdString() << "\n";
  expect(idx.value("ok").toBool(), "index: summary route loaded");
  const QString dom_probe =
      "JSON.stringify({kpis: document.querySelectorAll('.viz-kpi').length,"
      " cards: document.querySelectorAll('a.viz-card').length,"
      " errors: [...document.querySelectorAll('.viz-error')].map(n => n.textContent),"
      " footer: (document.querySelector('.viz-footer') || {}).textContent || ''})";
  QJsonObject d = js_json(panel, dom_probe);
  std::cout << "index dom = " << QJsonDocument(d).toJson(QJsonDocument::Compact).toStdString() << "\n";
  expect(d.value("kpis").toInt() == fixture_count("summary.json", "kpis"), "index: one KPI tile per summary KPI");
  expect(d.value("cards").toInt() == 3, "index: Flow, Density and Compare cards");
  expect(d.value("errors").toArray().isEmpty(), "index: no error panels");
  expect(d.value("footer").toString().contains("synthetic") && !d.value("footer").toString().contains("offline fixtures"),
         "index: footer names the route's source and is not in fixtures mode");
  expect(saw_viz(fake, "summary", "range=all"), "index: GET /research/viz/summary?range=all");

  // Flow, reached through the page's own nav link (same-origin navigation must be allowed).
  js_sync(panel, "document.querySelector('header nav a[href*=\"flow.html\"]').click(); 'ok'");
  const QJsonObject flow = wait_viz_ready(panel, "flow", 30000);
  expect(flow.value("ok").toBool() && flow.value("view").toString() == "sankey", "flow: sankey loaded via nav link");
  const auto flow_counts = [&] {
    return js_json(panel,
                   "JSON.stringify({nodes: document.querySelectorAll('.flow-stage .node').length,"
                   " ribbons: document.querySelectorAll('.flow-stage .ribbon').length,"
                   " loading: document.querySelectorAll('.flow-stage .viz-loading').length,"
                   " errors: document.querySelectorAll('.viz-error').length,"
                   " title: (document.querySelector('.flow-hero h2') || {}).textContent || ''})");
  };
  d = flow_counts();
  std::cout << "flow dom = " << QJsonDocument(d).toJson(QJsonDocument::Compact).toStdString() << "\n";
  const int links = fixture_count("flows-tasks.json", "links");
  expect(d.value("nodes").toInt() == fixture_count("flows-tasks.json", "nodes") && d.value("ribbons").toInt() >= 1 &&
             d.value("ribbons").toInt() <= links && d.value("errors").toInt() == 0,
         "flow: one sankey node per state, ribbons for the transitions");
  expect(saw_viz(fake, "flows", "kind=tasks"), "flow: GET /research/viz/flows?kind=tasks");
  for (const QString& view : {QStringLiteral("network"), QStringLiteral("machines")}) {
    js_sync(panel, QStringLiteral("location.hash = 'view=%1'; 'ok'").arg(view));
    const QString title = view == "network" ? "Network" : "Machines";
    const bool drawn = wait_until([&] {
      d = flow_counts();
      return d.value("title").toString() == title && d.value("loading").toInt() == 0 && d.value("nodes").toInt() > 0;
    }, 15000);
    std::cout << "flow/" << view.toStdString() << " dom = " << QJsonDocument(d).toJson(QJsonDocument::Compact).toStdString()
              << "\n";
    expect(drawn && d.value("errors").toInt() == 0, "flow: " + view.toStdString() + " view drawn");
    expect(saw_viz(fake, view, "range=all"), "flow: GET /research/viz/" + view.toStdString());
  }

  js_sync(panel, "document.querySelector('header nav a[href*=\"density.html\"]').click(); 'ok'");
  const QJsonObject dens = wait_viz_ready(panel, "density", 30000);
  expect(dens.value("ok").toBool(), "density: activity, scores and diverging loaded");
  d = js_json(panel,
              "JSON.stringify({hex: (document.querySelector('canvas.hex-grid') || {getAttribute: () => ''}).getAttribute('aria-label'),"
              " labels: [...document.querySelectorAll('svg.viz-chart[aria-label]')].map(s => s.getAttribute('aria-label')),"
              " errors: document.querySelectorAll('.viz-error').length})");
  std::cout << "density dom = " << QJsonDocument(d).toJson(QJsonDocument::Compact).toStdString() << "\n";
  const QString labels = QJsonDocument(d.value("labels").toArray()).toJson(QJsonDocument::Compact);
  expect(d.value("hex").toString().contains(QStringLiteral("%1 days by 24 hours").arg(fixture_count("activity-bus.json", "days"))),
         "density: hex map covers every day of the activity route");
  expect(labels.contains(QStringLiteral("%1 shots by %2 seeds, %3 runs")
                             .arg(fixture_count("scores.json", "shots"))
                             .arg(fixture_count("scores.json", "seeds"))
                             .arg(fixture_count("scores.json", "cells"))),
         "density: score dot matrix drawn from the scores route");
  expect(labels.contains(QStringLiteral("for %1 items").arg(fixture_count("diverging-playtests.json", "series"))),
         "density: mirrored bars drawn from the diverging route");
  expect(d.value("errors").toInt() == 0, "density: no error panels");
  expect(saw_viz(fake, "activity", "kind=bus") && saw_viz(fake, "scores", "range=all") &&
             saw_viz(fake, "diverging", "kind=playtests"),
         "density: GET activity?kind=bus, scores, diverging?kind=playtests");

  js_sync(panel, "document.querySelector('header nav a[href*=\"compare.html\"]').click(); 'ok'");
  const QJsonObject cmp = wait_viz_ready(panel, "compare", 30000);
  expect(cmp.value("ok").toBool(), "compare: radar and bubbles loaded");
  const auto cmp_counts = [&] {
    return js_json(panel, "JSON.stringify({raw: document.querySelectorAll('.ax-raw').length,"
                          " bubbles: document.querySelectorAll('.cmp-zoomg .b-val').length,"
                          " errors: document.querySelectorAll('.viz-error').length})");
  };
  d = cmp_counts();
  std::cout << "compare dom = " << QJsonDocument(d).toJson(QJsonDocument::Compact).toStdString() << "\n";
  const int axes = fixture_count("radar.json", "axes"), picks = std::min(3, fixture_count("radar.json", "series"));
  expect(d.value("raw").toInt() == axes * picks, "compare: radar raw value per axis for each picked run");
  expect(d.value("bubbles").toInt() >= 1 && d.value("errors").toInt() == 0, "compare: packed bubbles drawn");
  expect(saw_viz(fake, "radar", "range=all") && saw_viz(fake, "bubbles", "kind=hpo"), "compare: GET radar, bubbles?kind=hpo");
  // Range pill: 1M re-requests both routes with range=1m and redraws.
  js_sync(panel, "document.querySelector('.viz-pills button[data-range=\"1m\"]').click(); 'ok'");
  expect(wait_until([&] { return saw_viz(fake, "radar", "range=1m") && saw_viz(fake, "bubbles", "range=1m"); }, 10000),
         "compare: 1M pill requests range=1m");
  expect(wait_until([&] {
           d = cmp_counts();
           return d.value("raw").toInt() == axes * picks;
         }, 10000) && js_sync(panel, "location.hash").contains("range=1m"),
         "compare: redrawn after the range change, range kept in the hash");

  for (const auto& s : fake.seen) {
    expect(!s.path.startsWith("/benchlab/insights/fixtures/"), "live mode never reads the page's own fixtures");
  }
  for (const QString& name : viz_default_kinds().keys()) {
    expect(saw_viz(fake, name, "range="), "every contract route was requested: " + name.toStdString());
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  const QString page = argc > 1 ? QString::fromLocal8Bit(argv[1]) : QStringLiteral("analytics.html");
  expect(WebPanel::has_engine(), "built with Qt WebEngine");
  FakeControl fake;
  auto* panel = new WebPanel(page);
  panel->set_endpoint(fake.url(), "Bearer test-token");
  panel->resize(1600, 1000);
  panel->show();  // first show loads the page
  expect(wait_until([&] { return panel->loaded(); }, 30000), "page loaded: " + panel->page_url().toStdString());

  const bool insights = page.startsWith("insights/");
  QJsonObject r;
  if (!insights) {
    QString ready;
    const bool got = wait_until([&] {
      panel->run_js("JSON.stringify(window.benchlabReady || null)", [&](const QString& v) { ready = v; });
      QElapsedTimer t;
      t.start();
      while (t.elapsed() < 150) QApplication::processEvents(QEventLoop::AllEvents, 20);
      return !ready.isEmpty() && ready != "null";
    }, 45000);
    expect(got, "page reported ready");
    std::cout << "benchlabReady = " << ready.toStdString() << "\n";
    r = QJsonDocument::fromJson(ready.toUtf8()).object();
    expect(!r.contains("error"), "no page error: " + r.value("error").toString().toStdString());
  }

  if (insights) {
    check_insights(panel, fake);
  } else if (page == "analytics.html") {
    expect(r.value("runs").toInt() == 3, "3 scored runs rendered");
    expect(r.value("perImage").toInt() == 12, "12 per-image score rows (3 runs x 4, missing images still scored rows)");
    const QString embed = r.value("embed").toString(), surface = r.value("surface").toString();
    expect(embed == "3d" || embed == "2d", "embedding rendered (" + embed.toStdString() + ")");
    expect(surface == "3d" || surface == "2d", "landscape rendered (" + surface.toStdString() + ")");
    QString counts;
    panel->run_js("JSON.stringify({rows: document.querySelectorAll('#p-table tbody tr').length,"
                  " pcs: document.querySelectorAll('#p-parallel .pc').length,"
                  " dots: document.querySelectorAll('#p-scatter .dot').length,"
                  " pd: document.querySelectorAll('#p-persist .pd').length,"
                  " alerts: document.querySelectorAll('#p-health li').length,"
                  " sigRows: document.querySelectorAll('#p-sig .sig-row').length,"
                  " impRows: document.querySelectorAll('#p-importance .imp-row').length,"
                  " cmpRows: document.querySelectorAll('#p-compare tbody tr').length})",
                  [&](const QString& v) { counts = v; });
    expect(wait_until([&] { return !counts.isEmpty(); }, 5000), "DOM counts");
    std::cout << "dom = " << counts.toStdString() << "\n";
    const QJsonObject c = QJsonDocument::fromJson(counts.toUtf8()).object();
    // The default score key is dev_t1: the child run only has dev_t2, so it has no line or dots.
    expect(c.value("rows").toInt() == 3 && c.value("pcs").toInt() == 2, "table rows + parallel lines per dev_t1 run");
    expect(c.value("dots").toInt() == 8, "per-image scatter dots (dev_t1)");
    expect(c.value("pd").toInt() >= 2 && c.value("alerts").toInt() >= 2, "persistence pairs + health alerts");
    expect(c.value("sigRows").toInt() == 2, "L4 significance forest plot rows");
    expect(c.value("impRows").toInt() == 2, "L4 parameter importance bars");
    expect(c.value("cmpRows").toInt() >= 2, "L4 run comparison metric + shot rows");
    // Linking: selecting a run in the store marks its table row.
    QString sel;
    panel->run_js("window.benchlab.store.set({selectedRun: '_agent_claude_bench_cfg4'}); 'ok'", nullptr);
    wait_until([] { return false; }, 300);
    panel->run_js("document.querySelectorAll('#p-table tr.sel').length + ',' + document.querySelectorAll('#p-parallel .pc.dim').length",
                  [&](const QString& v) { sel = v; });
    expect(wait_until([&] { return !sel.isEmpty(); }, 5000) && sel == "1,1", "store selection links table + parallel (" +
                                                                              sel.toStdString() + ")");
  } else {
    expect(r.value("panels").toInt() >= 12, "lab renders at least 12 panels");
    expect(r.value("runs").toInt() == 3 && r.value("edges").toInt() == 2, "3 runs, 2 lineage edges");
    expect(wait_until([&] { return fake.jobs_polls >= 2; }, 12000), "lab polls the job queue live");
    QString counts;
    const auto probe = [&] {
      counts.clear();
      panel->run_js("JSON.stringify({nodes: document.querySelectorAll('#l-lineage .node').length,"
                    " edges: document.querySelectorAll('#l-lineage .edge').length,"
                    " kpis: document.querySelectorAll('#l-kpi .kpi').length,"
                    " thumbs: document.querySelectorAll('#l-thumbs figure').length,"
                    " og: document.querySelectorAll('#l-thumbs figure.og').length,"
                    " jobs: document.querySelectorAll('#l-queue tbody tr').length,"
                    " held: document.querySelectorAll('#l-gpu dd.held').length,"
                    " radar: document.querySelectorAll('#l-radar .area').length,"
                    " ages: [...document.querySelectorAll('.age')].filter(a => a.textContent.startsWith('live')).length})",
                    [&](const QString& v) { counts = v; });
      return wait_until([&] { return !counts.isEmpty(); }, 5000);
    };
    expect(probe(), "lab DOM counts");
    std::cout << "dom = " << counts.toStdString() << "\n";
    QJsonObject c = QJsonDocument::fromJson(counts.toUtf8()).object();
    expect(c.value("nodes").toInt() == 3 && c.value("edges").toInt() == 2, "lineage constellation 3 nodes / 2 edges");
    expect(c.value("kpis").toInt() == 6 && c.value("jobs").toInt() == 1 && c.value("held").toInt() == 1, "KPIs, job row, held slot");
    expect(c.value("thumbs").toInt() == 6 && c.value("og").toInt() == 2, "thumbnails: OG first + every variant");
    expect(c.value("ages").toInt() >= 10, "live age labels on the panels");
    // Selecting the child run (has a base) links radar (2 series) and thumbnails (5: 1 missing placeholder kept).
    panel->run_js("window.benchlab.store.set({selectedRun: '_agent_claude_bench_child'}); 'ok'", nullptr);
    wait_until([] { return false; }, 800);
    expect(probe(), "lab DOM counts after selection");
    c = QJsonDocument::fromJson(counts.toUtf8()).object();
    expect(c.value("radar").toInt() == 2, "radar: selected vs its base");
    expect(c.value("thumbs").toInt() == 6, "child thumbnails incl. the missing placeholder");
    expect(fake.images_served >= 5, "thumbnails fetched through control image routes");
  }

  int data_requests = 0, with_bearer = 0;
  for (const auto& s : fake.seen) {
    if (!s.path.startsWith("/research/")) continue;
    ++data_requests;
    with_bearer += s.auth == "Bearer test-token" ? 1 : 0;
  }
  expect(data_requests >= 3 && data_requests == with_bearer, "every data request carried the bearer");

  // Off-origin isolation: a different localhost port gets neither Authorization headers nor navigation.
  QTcpServer off_srv;
  expect(off_srv.listen(QHostAddress::LocalHost, 0), "off-origin test server listens");
  bool off_got_bearer = false, off_got_nav = false;
  QObject::connect(&off_srv, &QTcpServer::newConnection, &off_srv, [&]() {
    while (QTcpSocket* s = off_srv.nextPendingConnection()) {
      QObject::connect(s, &QTcpSocket::readyRead, s, [s, &off_got_bearer, &off_got_nav]() {
        const QByteArray raw = s->readAll();
        const QByteArray lower = raw.toLower();
        if (lower.contains("authorization:")) off_got_bearer = true;
        if (raw.startsWith("GET /nav ")) off_got_nav = true;
        s->write("HTTP/1.1 200 OK\r\nAccess-Control-Allow-Origin: *\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok");
        s->disconnectFromHost();
      });
      QObject::connect(s, &QTcpSocket::disconnected, s, &QObject::deleteLater);
    }
  });
  const QString off_url = QStringLiteral("http://127.0.0.1:%1").arg(off_srv.serverPort());
  panel->run_js(QStringLiteral("fetch('%1/leak').catch(()=>{}); 'ok';").arg(off_url), nullptr);
  wait_until([] { return false; }, 350);
  expect(!off_got_bearer, "off-origin fetch received no bearer header");
  panel->run_js(QStringLiteral("window.location = '%1/nav'; 'ok';").arg(off_url), nullptr);
  wait_until([] { return false; }, 350);
  expect(!off_got_nav, "off-origin navigation refused by BenchWebPage");
  expect(panel->console_errors().isEmpty(),
         "no JS console errors: " + panel->console_errors().join(" | ").toStdString());

  const QString dir = qEnvironmentVariable("RP_BENCH_SHOT_DIR");
  if (!dir.isEmpty()) {
    QDir().mkpath(dir);
    wait_until([] { return false; }, 800);
    // GPU-composited web content is not in QWidget::grab(); on a real X server (Xvfb) read
    // the window back from the screen instead.
    const QPixmap shot = QGuiApplication::platformName() == "xcb" ? panel->screen()->grabWindow(panel->winId())
                                                                   : panel->grab();
    shot.save(dir + "/benchlab_web_" + QString(page).replace(".html", "").replace('/', '_') + ".png");
  }
  // Keep the window up for an external screenshot (e.g. `import -window root` on Xvfb).
  if (const int hold = qEnvironmentVariableIntValue("RP_BENCH_HOLD_MS"); hold > 0) {
    std::cout << "holding " << hold << " ms\n" << std::flush;
    wait_until([] { return false; }, hold);
  }
  std::cout << "bench_web_smoke_test(" << page.toStdString() << "): " << g_checks << " checks passed\n";
  delete panel;
  return 0;
}
