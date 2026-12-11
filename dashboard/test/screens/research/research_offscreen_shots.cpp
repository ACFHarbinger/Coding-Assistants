// Offscreen pictures of the Research screen against a control server you
// start yourself (never the overseer's): the widgets are rendered with
// QWidget::grab() on Qt's offscreen platform, so no window is opened and
// nothing of the desktop is captured. Settings are isolated.
//
//   research_offscreen_shots --url http://127.0.0.1:<port> --token <token>
//       --out <dir outside the repo> [--qss <stylesheet file>] [--tag <name>]
//       [--runs <run>,<run>,…] [--compare <run>:<other run>]
//
// Writes <tag>_runs.png (the Runs tab), per run <tag>_run_<name>.png (the
// whole detail pane at full height), <tag>_leaderboard.png, <tag>_lineage.png,
// <tag>_queue.png, <tag>_launch.png and <tag>_compare.png.

#include <QApplication>
#include <QCheckBox>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QPixmap>
#include <QScrollArea>
#include <QTabWidget>
#include <QTableWidget>

#include <functional>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/research/research_insights_panels.hpp"
#include "screens/research/research_net.hpp"
#include "screens/research/research_runs_panel.hpp"
#include "screens/research/research_screen.hpp"

using namespace rp::dashboard::research;

namespace {

bool wait_until(const std::function<bool()>& pred, int ms) {
  QElapsedTimer t;
  t.start();
  while (!pred()) {
    if (t.elapsed() > ms) return false;
    QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
  return true;
}

void settle(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
}

QString arg_value(const QStringList& args, const QString& name, const QString& fallback = QString()) {
  const int i = args.indexOf(name);
  return i >= 0 && i + 1 < args.size() ? args[i + 1] : fallback;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");  // never a real window
  QApplication app(argc, argv);
  const QStringList args = app.arguments();
  const QString url = arg_value(args, "--url");
  const QString out = arg_value(args, "--out");
  const QString tag = arg_value(args, "--tag", "research");
  if (url.isEmpty() || out.isEmpty()) {
    std::cerr << "usage: research_offscreen_shots --url <control server> --out <dir> [--token T] "
                 "[--qss file] [--tag name] [--runs a,b] [--compare a:b]\n";
    return 2;
  }
  QDir().mkpath(out);
  if (const QString qss = arg_value(args, "--qss"); !qss.isEmpty()) {
    QFile f(qss);
    if (f.open(QIODevice::ReadOnly)) app.setStyleSheet(QString::fromUtf8(f.readAll()));
  }
  const QString token = arg_value(args, "--token");

  const auto control = rp::dashboard::validate_control_url(url.toStdString());
  if (!control.ok) {
    std::cerr << "bad --url: " << control.error << "\n";
    return 2;
  }
  rp::dashboard::ApiTarget target{control.url, {}};
  if (!token.isEmpty()) target.auth.authorization_header = "Bearer " + token.toStdString();
  rp::dashboard::ApiClient api(target);

  ResearchWidget w;
  w.set_api_client(&api);
  w.resize(1900, 1150);
  w.show();
  w.reload();
  w.show_tab(ResearchWidget::RunsTab);
  RunsPanel* runs = w.runs();
  if (!wait_until([&] { return !runs->runs().empty(); }, 15000)) {
    std::cerr << "no runs from " << url.toStdString() << "\n";
    return 1;
  }
  wait_until([&] { return !runs->lineage_nodes().empty(); }, 15000);
  int written = 0;
  auto save = [&](QWidget* widget, const QString& name) {
    const QString path = out + "/" + tag + "_" + name + ".png";
    if (widget->grab().save(path)) {
      ++written;
      std::cout << path.toStdString() << "\n";
    } else {
      std::cerr << "could not write " << path.toStdString() << "\n";
    }
  };
  auto load_run = [&](const QString& name) {
    runs->select_run(name);
    if (!wait_until([&] { return runs->detail().name == name.toStdString(); }, 15000)) return false;
    // Images arrive asynchronously: wait until the count stops growing.
    int last = -1;
    for (int i = 0; i < 40; ++i) {
      settle(400);
      w.client()->wait_for_decodes();
      settle(100);
      if (runs->loaded_image_count() == last && w.client()->in_flight() == 0) break;
      last = runs->loaded_image_count();
    }
    return true;
  };

  QStringList names = arg_value(args, "--runs").split(',', Qt::SkipEmptyParts);
  if (names.isEmpty()) {
    for (const auto& r : runs->runs()) names << QString::fromStdString(r.name);
  }
  bool first = true;
  for (const QString& name : names) {
    if (!load_run(name)) {
      std::cerr << "run did not load: " << name.toStdString() << "\n";
      continue;
    }
    if (first) {
      save(&w, "runs");
      first = false;
    }
    // The whole detail pane, not only what fits the viewport.
    QWidget* content = runs->detail_scroll()->widget();
    content->resize(content->sizeHint().expandedTo(runs->detail_scroll()->viewport()->size()));
    settle(150);
    save(content, "run_" + name);
  }

  runs->show_side_view(RunsPanel::LeaderboardSide);
  settle(400);
  save(runs->side_tabs(), "leaderboard");
  runs->show_side_view(RunsPanel::LineageSide);
  settle(400);
  save(runs->side_tabs(), "lineage");
  runs->show_side_view(RunsPanel::QueueSide);
  wait_until([&] { return !runs->queue_watcher()->gpu_text().startsWith("…"); }, 8000);
  settle(1200);
  save(runs->side_tabs(), "queue");
  runs->show_side_view(RunsPanel::ListView);
  settle(300);
  save(runs->side_tabs(), "list");

  runs->open_launch_dialog();
  if (LaunchDialog* dlg = runs->launch_dialog()) {
    LaunchForm form;
    form.name = "g_cfg35c";
    form.agent = "claude";
    form.shots = "all";
    form.edit = "w['cfg']={v}";
    form.rebase = true;
    form.extra = true;
    dlg->set_form(form);
    dlg->set_sweep(true);
    dlg->set_sweep_values("3.0, 3.5, 4.0");
    settle(300);
    save(dlg, "launch");
    dlg->reject();
  }

  const QStringList pair = arg_value(args, "--compare").split(':', Qt::SkipEmptyParts);
  if (pair.size() == 2 && load_run(pair[0])) {
    runs->set_compare(pair[1]);
    wait_until([&] { return runs->compare_run() == pair[1]; }, 8000);
    settle(2500);
    w.client()->wait_for_decodes();
    settle(300);
    save(&w, "compare");
  }
  std::cout << written << " PNG(s) in " << out.toStdString() << "\n";
  return written > 0 ? 0 : 1;
}
