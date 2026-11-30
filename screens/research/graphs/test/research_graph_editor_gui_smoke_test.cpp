// Offscreen GUI smoke for ResearchGraphEditor: load a fixture, select a node,
// edit a value through the form, save to a temp dir, refuse the UI format,
// refuse overwriting the opened file and refuse saving an invalid graph.

#include "dashboard/testutil/isolated_settings.hpp"
#include <QApplication>
#include <QComboBox>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QGraphicsScene>
#include <QImage>
#include <QLabel>
#include <QLineEdit>
#include <QMetaObject>
#include <QSpinBox>
#include <QStandardPaths>
#include <QTemporaryDir>

#include <clocale>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>

#include "dashboard/screens/research/graphs/research_graph_editor.hpp"

namespace rg = rp::dashboard::research_graphs;

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "RESEARCH GRAPHS GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

QString fixture(const char* name) {
  return QString::fromStdString((std::filesystem::path(__FILE__).parent_path() / "fixtures" / name).string());
}

bool image_not_blank(const QImage& img) {
  if (img.isNull() || img.width() < 8 || img.height() < 8) return false;
  const QRgb first = img.pixel(img.width() / 2, img.height() / 2);
  for (int y = 8; y < img.height() - 8; y += 7) {
    for (int x = 8; x < img.width() - 8; x += 7) {
      if (img.pixel(x, y) != first) return true;
    }
  }
  return false;
}

template <typename Pred>
bool pump_until(QApplication& app, Pred pred, int ms) {
  QElapsedTimer t;
  t.start();
  while (!pred() && t.elapsed() < ms) app.processEvents(QEventLoop::AllEvents, 20);
  return pred();
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  // Never talk to a real ComfyUI from the test: loopback discard port.
  if (qEnvironmentVariableIsEmpty("COMFYUI_URL")) qputenv("COMFYUI_URL", "http://127.0.0.1:9");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QTemporaryDir tmp;
  check(tmp.isValid(), "temp dir");

  std::unique_ptr<QWidget> host(rg::create_research_graph_editor(nullptr));
  auto* ed = qobject_cast<rg::ResearchGraphEditor*>(host.get());
  check(ed != nullptr, "factory returns ResearchGraphEditor");
  if (!ed) return 1;
  ed->resize(1280, 800);
  ed->show();

  // object_info is fetched asynchronously and fails fast -> offline line.
  check(pump_until(app, [&] { return ed->object_info_status_text().contains("offline"); }, 8000),
        "offline status line, got: " + ed->object_info_status_text().toStdString());
  check(ed->object_info_status_text() == QStringLiteral("ComfyUI offline — no type info"), "exact offline text");

  QString err;
  check(ed->open_file(fixture("small_api.json"), &err), "open small: " + err.toStdString());
  check(ed->has_workflow() && ed->workflow().nodes().size() == 7, "7 nodes loaded");
  check(ed->scene()->items().size() >= 7 + 9, "scene has nodes and edges");
  app.processEvents();

  check(ed->select_node("3"), "select KSampler");
  app.processEvents();
  check(ed->selected_node() == "3", "selection tracked");
  QWidget* form = ed->form_widget();
  check(form != nullptr, "form exists");
  auto* steps = form ? form->findChild<QSpinBox*>("input:steps") : nullptr;
  check(steps != nullptr && steps->value() == 28, "steps spin box shows 28");
  auto* model = form ? form->findChild<QLabel*>("link:model") : nullptr;
  check(model && model->text().startsWith(QStringLiteral("→ node 4[0]")), "link shown read-only");
  auto* seed = form ? form->findChild<QLineEdit*>("input:seed") : nullptr;
  check(seed && seed->text() == "18446744073709551615", "64-bit seed in a line edit");
  if (steps) steps->setValue(31);
  app.processEvents();
  const auto* ks = ed->workflow().node("3");
  check(ks && ks->input("steps")->display == "31", "edit reached the model");
  check(ed->change_summary().size() == 1 && ed->change_summary()[0].contains("steps: 28 -> 31"),
        "change summary lists steps");

  // Save into the temp dir; re-read and check.
  const QString out = tmp.filePath("small_edited.json");
  check(ed->save_as(out, &err), "save_as: " + err.toStdString());
  QFile f(out);
  check(f.open(QIODevice::ReadOnly), "saved file readable");
  const QByteArray saved = f.readAll();
  check(saved.contains("\"steps\": 31,"), "saved steps 31");
  check(saved.contains("\"title\": \"Load Checkpoint\""), "saved keeps _meta");
  QFile orig(fixture("small_api.json"));
  check(orig.open(QIODevice::ReadOnly) && orig.readAll().contains("\"steps\": 28,"), "fixture untouched");

  // Never overwrite the opened file.
  check(!ed->save_as(fixture("small_api.json"), &err) && err.contains("never overwrites"), "refuse overwrite");

  // An invalid edit blocks Save As.
  check(ed->select_node("9"), "select SaveImage");
  app.processEvents();
  auto* prefix = ed->form_widget()->findChild<QLineEdit*>("input:filename_prefix");
  check(prefix != nullptr, "filename_prefix line edit");
  if (prefix) {
    prefix->setText("${prefix}");
    QMetaObject::invokeMethod(prefix, "editingFinished");
  }
  app.processEvents();
  check(!ed->validate_now().isEmpty(), "validation reports the token");
  check(!ed->save_as(tmp.filePath("invalid.json"), &err) && err.contains("validation"), "refuse invalid save");
  check(!QFile::exists(tmp.filePath("invalid.json")), "nothing written when invalid");

  // object_info supplied directly: combos appear.
  QFile oi(fixture("object_info_min.json"));
  check(oi.open(QIODevice::ReadOnly), "object_info fixture");
  check(ed->set_object_info_json(oi.readAll(), &err), "set_object_info_json");
  check(ed->object_info_available(), "object_info available");
  check(ed->select_node("3"), "select KSampler again");
  app.processEvents();
  auto* sampler = ed->form_widget()->findChild<QComboBox*>("input:sampler_name");
  check(sampler && sampler->count() == 3 && sampler->currentData().toString() == "euler_ancestral",
        "sampler_name combo from object_info");

  // UI-format file is refused; the open workflow stays.
  check(!ed->open_file(fixture("ui_format.json"), &err) && err.contains("UI-format"), "UI format refused");
  check(ed->has_workflow() && ed->workflow().nodes().size() == 7, "previous workflow kept");

  // A graph received over the network (Research Runs tab → Graphs tab).
  {
    QFile jf(fixture("small_api.json"));
    check(jf.open(QIODevice::ReadOnly), "read small fixture");
    check(ed->open_json(jf.readAll(), QStringLiteral("_agent_x_run · dev3_gym_s101.json")), "open_json");
    check(!ed->open_json(QByteArray("{\"nodes\": [], \"links\": []}"), QStringLiteral("ui.json")),
          "open_json refuses UI format");
  }

  // Runner-shaped graph renders.
  check(ed->open_file(fixture("runner_shape_api.json"), &err), "open runner: " + err.toStdString());
  ed->fit_to_view();
  // Keep a node selected so teardown with a live selection is covered too.
  check(ed->select_node("33"), "select runner KSampler");
  app.processEvents();
  const QImage img = ed->grab().toImage();
  check(image_not_blank(img), "editor renders");
  const QByteArray shot_dir = qgetenv("RP_GRAPHS_SCREENSHOT_DIR");
  if (!shot_dir.isEmpty()) {
    QDir().mkpath(QString::fromLocal8Bit(shot_dir));
    ed->grab().save(QString::fromLocal8Bit(shot_dir) + "/research_graph_editor.png");
  }

  if (g_failures) {
    std::cerr << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "research_graphs_gui_smoke: all passed\n";
  return 0;
}
