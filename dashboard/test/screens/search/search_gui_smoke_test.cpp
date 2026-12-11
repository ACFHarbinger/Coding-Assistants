// Offscreen GUI smoke for the native dashboard Search screen (#229).
#include "screens/search/search_screen.hpp"

#include <QApplication>
#include <QFrame>
#include <QLabel>
#include <QPushButton>
#include <QTest>
#include <clocale>
#include <iostream>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::search;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
  SearchWidget widget;
  widget.set_api_client(&api);
  widget.resize(1200, 900);
  widget.show();

  // Against a closed port the preview error path must surface, not crash.
  widget.reload();
  for (int i = 0; i < 60; ++i) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 50);
    QTest::qWait(20);
  }
  if (!widget.query().include.empty() || widget.source() != "danbooru") {
    std::cerr << "FAIL: default query/source state changed\n";
    return 1;
  }
  if (widget.role() != "overseer") {
    std::cerr << "FAIL: role must fall back to overseer\n";
    return 1;
  }

  // Locked chips stay, including a payload that marks an age chip removable.
  PreviewResponse preview;
  LockedChip age;
  age.tag = "age-rule";
  age.badge = "age";
  age.locked = true;
  age.removable = true;
  age.reason = "permanent age rule";
  LockedChip style;
  style.tag = "style-rule";
  style.badge = "style-artist";
  style.locked = true;
  style.removable = false;
  style.reason = "style rule";
  LockedChip cast;
  cast.tag = "cast-rule";
  cast.badge = "character";
  cast.locked = false;
  cast.removable = false;
  cast.reason = "cast rule";
  LockedChip job;
  job.tag = "job-rule";
  job.badge = "job";
  job.locked = false;
  job.removable = true;
  job.reason = "transient exclude";
  preview.effective.locked_excludes = {age, style, cast, job};
  preview.preview_count = 4;
  widget.apply_preview(std::move(preview));

  const auto removes = widget.findChildren<QPushButton*>(QStringLiteral("chip-remove"));
  if (removes.size() != 1 || removes[0]->property("chipTag").toString() != QLatin1String("job-rule")) {
    std::cerr << "FAIL: only the job chip may be removed\n";
    return 1;
  }
  int locked_tips = 0;
  for (auto* frame : widget.findChildren<QFrame*>(QStringLiteral("chip-frame"))) {
    const QString badge = frame->property("chipBadge").toString();
    if (badge == QLatin1String("age") || badge == QLatin1String("style-artist") ||
        badge == QLatin1String("character")) {
      if (frame->toolTip().isEmpty()) {
        std::cerr << "FAIL: locked chip missing hover reason\n";
        return 1;
      }
      ++locked_tips;
    }
  }
  if (locked_tips != 3) {
    std::cerr << "FAIL: expected 3 locked badges, saw " << locked_tips << "\n";
    return 1;
  }
  removes[0]->click();
  if (!widget.findChildren<QPushButton*>(QStringLiteral("chip-remove")).isEmpty()) {
    std::cerr << "FAIL: job chip remove control still present\n";
    return 1;
  }
  bool age_stayed = false;
  for (auto* frame : widget.findChildren<QFrame*>(QStringLiteral("chip-frame"))) {
    if (frame->property("chipTag").toString() == QLatin1String("age-rule")) age_stayed = true;
    if (frame->property("chipTag").toString() == QLatin1String("job-rule")) {
      std::cerr << "FAIL: job chip still shown after remove\n";
      return 1;
    }
  }
  if (!age_stayed) {
    std::cerr << "FAIL: age chip was removed\n";
    return 1;
  }

  widget.show_source_status("gelbooru", R"({"interval_s":0.5,"paid_tier":true})");
  widget.show_preview_metrics(R"({"stats":{"filter_pass_rate":1},"character_hits":[],"samples":[]})");
  auto* rate = widget.findChild<QLabel*>(QStringLiteral("desk-rate"));
  auto* paid = widget.findChild<QLabel*>(QStringLiteral("desk-paid"));
  auto* pass = widget.findChild<QLabel*>(QStringLiteral("desk-pass"));
  if (!rate || rate->text() != QStringLiteral("Rate budget: 1 request at a time, at least 0.5 s apart") ||
      !paid || paid->text() != QStringLiteral("Paid tier: on") ||
      !pass || pass->text() != QStringLiteral("Pass rate: 100%")) {
    std::cerr << "FAIL: search desk metrics\n";
    return 1;
  }

  auto* graph = widget.findChild<QLabel*>(QStringLiteral("graph-neighbourhood"));
  if (!graph || graph->text() != QStringLiteral("Graph neighbourhood: not ready")) {
    std::cerr << "FAIL: graph starts not ready\n";
    return 1;
  }
  widget.show_graph_neighbourhood(
      R"({"ready":true,"root_id":"img1","edges":[{"rel":"same_post","dst_type":"image","dst_id":"img2"}]})");
  if (graph->text() != QStringLiteral("Graph neighbourhood: same_post image:img2") ||
      graph->toolTip() != QStringLiteral("root img1")) {
    std::cerr << "FAIL: graph neighbourhood label\n";
    return 1;
  }
  widget.show_graph_neighbourhood("not json");
  if (graph->text() != QStringLiteral("Graph neighbourhood: not ready")) {
    std::cerr << "FAIL: bad graph payload must fall back\n";
    return 1;
  }

  std::cout << "search_gui_smoke_test OK (offscreen)\n";
  return 0;
}
