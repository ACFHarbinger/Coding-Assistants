// Offscreen GUI smoke test for the Bench Lab tab. A fake control server (QTcpServer)
// serves the Bench Lab fixtures and generated PNGs (each file a different colour), so the
// whole client path runs: runs list, compare grid (OG first, every variant, missing tile
// kept), A/B pairs, side-by-side, flicker, abs diff, and the launch dialog POST.
//
// Set RP_BENCH_SHOT_DIR to also save screenshots (QWidget::grab) there.

#include <QApplication>
#include <QBuffer>
#include <QComboBox>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QImage>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QTabWidget>
#include <QTcpServer>
#include <QTcpSocket>
#include <QUrl>
#include <QUrlQuery>

#include <cstdlib>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

#include "screens/research/benchlab/bench_annotate.hpp"
#include "screens/research/benchlab/bench_inspect.hpp"
#include "screens/research/benchlab/bench_web.hpp"
#include "screens/research/benchlab/bench_widgets.hpp"
#include "support/isolated_settings.hpp"
#include "core/json/json_lite.hpp"
#include "screens/research/register.hpp"
#include "screens/research/research_net.hpp"
#include "screens/research/research_screen.hpp"

using namespace rp::dashboard::research;
using namespace rp::dashboard::research::bench;

namespace {

int g_checks = 0;

void expect(bool cond, const std::string& msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

bool wait_until(const std::function<bool()>& pred, int ms = 8000) {
  QElapsedTimer t;
  t.start();
  while (!pred()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  return true;
}

QByteArray fixture(const QString& name) {
  QFile f(QStringLiteral(RP_BENCH_FIXTURE_DIR) + "/" + name);
  if (!f.open(QIODevice::ReadOnly)) {
    std::cerr << "missing fixture " << name.toStdString() << "\n";
    std::exit(2);
  }
  return f.readAll();
}

void shot(QWidget* w, const QString& name) {
  const QString dir = qEnvironmentVariable("RP_BENCH_SHOT_DIR");
  if (dir.isEmpty()) return;
  QDir().mkpath(dir);
  QApplication::processEvents();
  w->grab().save(dir + "/" + name + ".png");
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
  }
  QString url() const { return QStringLiteral("http://127.0.0.1:%1").arg(server_.serverPort()); }
  std::vector<Request> log;
  QByteArray annotations = fixture("bench_annotations_empty.json");
  int count(const QByteArray& method, const QString& prefix) const {
    int n = 0;
    for (const auto& r : log) n += (r.method == method && r.path.startsWith(prefix)) ? 1 : 0;
    return n;
  }

  // A 96x54 image: OG frames are blue-ish, generated ones vary with the file name and run.
  static QByteArray png_for(const QString& key, bool og) {
    QImage img(96, 54, QImage::Format_RGB32);
    const uint h = qHash(key);
    img.fill(og ? QColor(40, 90, 200) : QColor(int(h % 200) + 30, int((h / 7) % 200) + 30, 90));
    for (int x = 0; x < 30; ++x) img.setPixelColor(x + 10, 20, QColor(250, 250, 250));
    if (!og) {  // generated images carry alpha: a transparent and a half-transparent block
      img = img.convertToFormat(QImage::Format_ARGB32);
      for (int y = 40; y < 54; ++y) {
        for (int x = 0; x < 8; ++x) img.setPixelColor(x, y, QColor(0, 0, 0, 0));
        for (int x = 8; x < 16; ++x) img.setPixelColor(x, y, QColor(255, 255, 255, 128));
      }
    }
    QByteArray out;
    QBuffer buf(&out);
    buf.open(QIODevice::WriteOnly);
    img.save(&buf, "PNG");
    return out;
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
    s->write("HTTP/1.1 " + QByteArray::number(status) + " X\r\nContent-Type: " + type +
             "\r\nContent-Length: " + QByteArray::number(body.size()) + "\r\nConnection: close\r\n\r\n" + body);
    s->flush();
    s->disconnectFromHost();
  }

  QByteArray route(const Request& r, int& status, QByteArray& type) {
    const QString p = r.path;
    if (r.method == "GET" && p == "/research/runs") return fixture("bench_runs.json");
    if (r.method == "POST" && p == "/research/runs") {
      status = 202;
      return "{\"job\":{\"id\":\"0123456789abcdef0123456789abcdef\",\"status\":\"queued\"}}";
    }
    if (r.method == "GET" && p == "/research/bench/configs") return fixture("bench_configs.json");
    const QString prefix = "/research/bench/runs/";
    if (r.method == "GET" && p.startsWith(prefix)) {
      QString rest = p.mid(prefix.size());
      if (rest.endsWith("/annotations")) return annotations;
      if (rest.endsWith("/image_info")) {
        return "{\"name\":\"x.png\",\"format\":\"png\",\"width\":96,\"height\":54,\"colour\":\"RGBA\","
               "\"bit_depth\":8,\"alpha\":true,\"bytes\":2048}";
      }
      if (rest.endsWith("/image")) {
        const QString run = rest.chopped(6);
        type = "image/png";
        const QString kind = r.query.queryItemValue("kind");
        if (kind == "og") return png_for(r.query.queryItemValue("shot"), true);
        return png_for(run + "/" + r.query.queryItemValue("file"), false);
      }
      if (rest == "_agent_claude_bench_child") return fixture("bench_compare_child.json");
      if (rest == "_agent_claude_bench_base") return fixture("bench_compare_base.json");
    }
    if (r.method == "PUT" && p.endsWith("/annotations")) {
      // Echo the body back the way the server stores it (schema + run added).
      annotations = "{\"schema\":\"rp-bench-annotations@1\",\"run\":\"x\",\"updated_at\":\"now\"," + r.body.mid(1);
      return annotations;
    }
    status = 404;
    return "{\"error\":\"not found\"}";
  }

  QTcpServer server_;
  QHash<QTcpSocket*, QByteArray> pending_;
};

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  FakeControl fake;

  auto screen = create_research_screen();
  auto* w = dynamic_cast<ResearchWidget*>(screen->widget());
  expect(w != nullptr, "ResearchWidget");
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url(fake.url().toStdString()).url, {}});
  w->set_api_client(&api);
  w->resize(1500, 950);
  w->show();
  expect(w->tabs()->tabText(ResearchWidget::BenchLabTab) == "Bench Lab", "Bench Lab tab");
  bool has_cmd = false;
  for (const auto& c : screen->commands()) has_cmd = has_cmd || c.label == "Bench Lab: launch benchmark";
  expect(has_cmd, "Ctrl+K Bench Lab command");

  screen->on_activated({"research", {{"tab", "bench"}, {"bench_a", "_agent_claude_bench_child"}}});
  expect(w->current_tab() == ResearchWidget::BenchLabTab, "deep link opens Bench Lab");
  BenchLabWidget* lab = w->bench_lab();
  CompareView* cv = lab->compare();
  expect(wait_until([&] { return cv->run_a().name == "_agent_claude_bench_child"; }), "run A loaded");
  // Grid: 2 shots x (OG + 2 variants) = 6 tiles, the missing variant included.
  expect(wait_until([&] { return cv->grid_tile_count() == 6; }), "grid has OG + every variant (6 tiles)");
  const auto og_tiles = cv->grid_page()->findChildren<ImageCanvas*>("benchTileOg");
  expect(og_tiles.size() == 2, "one OG tile per shot");
  expect(wait_until([&] {
           int loaded = 0;
           for (auto* t : cv->grid_page()->findChildren<ImageCanvas*>()) loaded += t->image().isNull() ? 0 : 1;
           return loaded == 5;
         }),
         "5 tiles show images (the missing variant stays a labelled placeholder)");
  bool missing_labelled = false;
  for (auto* t : cv->grid_page()->findChildren<ImageCanvas*>()) {
    missing_labelled = missing_labelled || (t->image().isNull() && t->caption() == "dev2_bucket s202 (missing)");
  }
  expect(missing_labelled, "missing tile labelled");
  expect(fake.count("GET", "/research/bench/runs/_agent_claude_bench_child/image") >= 5, "images via control routes");
  expect(cv->status_text().contains("composite 0.7400 (dev_t2)"), "summary shows composite");
  shot(w, "benchlab_step1_grid");

  // A/B with the base run.
  cv->open_run("_agent_claude_bench_child", "_agent_claude_bench_base");
  expect(wait_until([&] { return cv->run_b().name == "_agent_claude_bench_base"; }), "run B loaded");
  expect(cv->pairs().size() == 4, "4 A/B pairs");
  cv->set_mode(CompareView::Mode::SideBySide);
  cv->set_sources(CompareView::Source::A, CompareView::Source::B);
  cv->select_pair(0);
  expect(wait_until([&] { return !cv->left_canvas()->image().isNull() && !cv->right_canvas()->image().isNull(); }),
         "side by side shows A and B");
  expect(cv->left_canvas()->caption().startsWith("A _agent_claude_bench_child") &&
             cv->right_canvas()->caption().startsWith("B _agent_claude_bench_base"),
         "A/B captions");
  shot(w, "benchlab_step1_ab_side_by_side");

  // OG vs gen, abs diff.
  cv->set_sources(CompareView::Source::Og, CompareView::Source::A);
  cv->set_mode(CompareView::Mode::Diff);
  expect(wait_until([&] { return cv->last_diff().width == 96; }), "abs diff computed on full images");
  expect(cv->last_diff().max > 0 && cv->last_diff().pct_over_10 > 50, "OG vs gen differ");
  expect(cv->right_canvas()->caption().startsWith("|left − right|"), "diff overlay shown");
  shot(w, "benchlab_step1_og_vs_gen_diff");

  // Flicker alternates the left canvas between the two sources.
  cv->set_mode(CompareView::Mode::Flicker);
  const QString c0 = cv->left_canvas()->caption();
  cv->flicker_step();
  const QString c1 = cv->left_canvas()->caption();
  cv->flicker_step();
  expect(c0 != c1 && cv->left_canvas()->caption() == c0, "flicker toggles OG ⇄ A");
  expect(!cv->right_canvas()->isVisible(), "flicker uses one canvas");

  // The missing variant pair: A side shows a placeholder, never a crash.
  cv->set_mode(CompareView::Mode::SideBySide);
  cv->set_sources(CompareView::Source::A, CompareView::Source::B);
  cv->select_pair(3);
  expect(wait_until([&] { return !cv->right_canvas()->image().isNull(); }), "B image of the missing-A pair");
  expect(cv->left_canvas()->image().isNull() && cv->left_canvas()->caption().endsWith("not available"),
         "A placeholder for the missing variant");

  // Launch dialog: validation, then POST kind=benchmark.
  lab->open_launch_dialog();
  expect(wait_until([&] { return lab->launch_dialog() != nullptr && lab->launch_dialog()->isVisible(); }), "dialog open");
  BenchLaunchDialog* dlg = lab->launch_dialog();
  expect(wait_until([&] { return dlg->findChild<QComboBox*>("benchConfig")->findData("cfg_a") >= 0; }), "configs listed");
  dlg->submit();
  expect(!dlg->error_text().isEmpty(), "empty name refused locally");
  dlg->findChild<QLineEdit*>("benchName")->setText("smoke_cfg");
  dlg->findChild<QComboBox*>("benchConfig")->setCurrentIndex(dlg->findChild<QComboBox*>("benchConfig")->findData("cfg_a"));
  dlg->findChild<QComboBox*>("benchBase")->setCurrentIndex(dlg->findChild<QComboBox*>("benchBase")->findData("_agent_claude_bench_base"));
  shot(dlg, "benchlab_step1_launch_dialog");
  dlg->submit();
  expect(wait_until([&] { return fake.count("POST", "/research/runs") == 1; }), "launch posted");
  rp::dashboard::json_lite::Value body;
  for (const auto& r : fake.log) {
    if (r.method == "POST") rp::dashboard::json_lite::parse(r.body.toStdString(), body);
  }
  expect(body.string_or("kind") == "benchmark" && body.string_or("config") == "cfg_a" &&
             body.string_or("base") == "_agent_claude_bench_base" && body.find("seeds")->arr_val.size() == 2,
         "launch body");
  expect(wait_until([&] { return !dlg->isVisible(); }), "dialog closes on 202");

  // --- step 2: Annotate ------------------------------------------------------
  cv->open_run("_agent_claude_bench_child");
  lab->tabs()->setCurrentWidget(lab->annotate());
  AnnotateView* av = lab->annotate();
  expect(wait_until([&] { return av->image_refs().size() == 5 && av->annotations().labels.size() == 14; }),
         "annotate lists OG per shot + every existing variant, vocabulary loaded");
  expect(av->image_refs()[0].kind == ImageRef::Kind::Og, "OG first");
  av->select_image(1);  // dev1_cap_s101.png
  AnnotationCanvas* canvas = av->canvas();
  expect(wait_until([&] { return !canvas->image().isNull(); }), "annotate image loaded");
  av->set_label("hands");
  av->set_defect("extra finger");
  av->set_severity(3);
  canvas->set_tool(AnnotationCanvas::Tool::BBox);
  canvas->press_at(0.1, 0.2);
  canvas->drag_to(0.3, 0.35);
  canvas->release_at(0.45, 0.6);
  expect(av->annotations().items.size() == 1 && av->dirty(), "bbox drawn");
  const auto& box = av->annotations().items[0];
  expect(box.label == "hands" && box.severity == 3 && box.points[1] == Point(0.45, 0.6), "bbox fields");
  canvas->set_tool(AnnotationCanvas::Tool::Polyline);
  canvas->press_at(0.6, 0.7);
  canvas->press_at(0.7, 0.75);
  canvas->press_at(0.8, 0.7);
  canvas->finish_polyline();
  av->set_label("lineart");
  canvas->set_tool(AnnotationCanvas::Tool::Point);
  canvas->press_at(0.5, 0.5);
  expect(av->annotations().items.size() == 3 && av->item_list()->count() == 3, "polyline + point added");
  expect(av->annotations().items[1].shape == Annotation::Shape::Polyline && av->annotations().items[1].points.size() == 3,
         "polyline has 3 points");
  // Select the box and change its severity; then pick item 2 (polyline) and verify item 2's
  // label/severity/note are NOT overwritten by item 0's form values (syncing_ guard regression).
  canvas->set_tool(AnnotationCanvas::Tool::Select);
  canvas->press_at(0.2, 0.3);
  expect(canvas->selected() == 0, "select picks the box");
  av->set_severity(1);
  expect(av->annotations().items[0].severity == 1, "editing the selection updates it");
  canvas->press_at(0.7, 0.75);
  expect(canvas->selected() == 1, "pick moves selection to polyline");
  expect(av->annotations().items[1].severity == 3 && av->annotations().items[1].label == "hands",
         "picking item 1 does not corrupt it with item 0 form values");
  av->item_list()->setCurrentRow(0);
  expect(canvas->selected() == 0, "item list click syncs canvas selection");
  canvas->press_at(0.2, 0.3);
  canvas->update();
  shot(w, "benchlab_step2_annotate");
  av->save();
  expect(wait_until([&] { return !av->dirty(); }), "saved");
  const Request* put = nullptr;
  for (const auto& r : fake.log) {
    if (r.method == "PUT") put = &r;
  }
  expect(put && put->path == "/research/bench/runs/_agent_claude_bench_child/annotations", "PUT route");
  rp::dashboard::json_lite::Value sent;
  expect(rp::dashboard::json_lite::parse(put->body.toStdString(), sent) && sent.find("items")->arr_val.size() == 3,
         "PUT carries 3 items");
  expect(sent.find("items")->arr_val[0].find("image")->string_or("file") == "dev1_cap_s101.png", "image ref in body");
  // Delete the selected annotation (select the point, then delete).
  expect(wait_until([&] { return !canvas->image().isNull(); }), "image back after save");
  canvas->press_at(0.5, 0.5);
  expect(canvas->selected() == 2, "select picks the point");
  av->delete_selected();
  expect(av->annotations().items.size() == 2 && av->dirty(), "delete marks dirty");

  expect(lab->tabs()->count() == 6 && lab->tabs()->tabText(3) == "Analytics" && lab->tabs()->tabText(4) == "Lab" &&
             lab->tabs()->tabText(5) == "Insights" && lab->tabs()->widget(5) == lab->insights(),
         "Bench Lab tabs: Compare, Annotate, Inspect, Analytics, Lab, Insights");
  expect(lab->insights()->page_url().endsWith("/benchlab/insights/index.html"), "Insights tab hosts insights/index.html");

  // --- step 3: Inspect -------------------------------------------------------
  lab->tabs()->setCurrentWidget(lab->inspect());
  InspectView* iv = lab->inspect();
  expect(wait_until([&] { return iv->image_refs().size() == 5 && !iv->source().isNull(); }), "inspect loads the first variant");
  expect(iv->image_refs()[0].kind == ImageRef::Kind::Og && iv->canvas()->caption().contains("dev1_cap_s101.png"),
         "first generated image selected, OG listed first");
  expect(wait_until([&] { return !iv->reference().isNull(); }), "reference (OG) loaded");
  expect(wait_until([&] { return iv->info_text().contains("PNG 96×54 · RGBA 8-bit · has alpha"); }), "image_info header");
  expect(iv->source_histograms().has_alpha() && iv->source_histograms().transparent == 8 * 14, "alpha coverage counted");
  iv->inspect_pixel(2, 45);
  expect(iv->current_sample().valid && iv->current_sample().a == 0, "transparent pixel readout");
  expect(iv->readout_text().contains("ARGB  #00000000"), "ARGB readout");
  iv->inspect_pixel(10, 45);
  expect(iv->current_sample().a == 128 || iv->current_sample().a == 127, "half alpha readout");
  expect(iv->readout_text().contains("ref   #FF285AC8"), "reference pixel + delta line");
  expect(iv->loupe()->samples().size() == 15 * 15, "loupe 15x15");
  iv->set_mode(InspectView::Mode::A);
  expect(iv->canvas()->caption().endsWith("· A") && qGray(iv->canvas()->image().pixel(10, 45)) > 100 &&
             qGray(iv->canvas()->image().pixel(2, 45)) == 0,
         "alpha channel split");
  iv->set_mode(InspectView::Mode::DiffHeatmap);
  expect(iv->diff_stats().width == 96 && iv->diff_stats().max > 0, "diff heatmap vs OG");
  expect(iv->js_luma() > 0.5, "JS divergence vs OG shown");
  expect(iv->findChild<QLabel*>("benchInspectStats")->text().contains("|Δ|"),
         "DiffHeatmap immediately populates |Δ| stats");
  iv->pin_pixel(20, 20);
  iv->inspect_pixel(30, 30);  // hover elsewhere is ignored while pinned only via the canvas signal
  shot(w, "benchlab_step3_inspect_heatmap");
  iv->set_mode(InspectView::Mode::Rgba);
  iv->pin_pixel(10, 45);
  shot(w, "benchlab_step3_inspect_rgba_alpha");

  std::cout << "bench_gui_smoke_test: " << g_checks << " checks passed\n";
  delete w;  // the screen does not own its widget (the main window does); free the web view before QApplication
  return 0;
}
