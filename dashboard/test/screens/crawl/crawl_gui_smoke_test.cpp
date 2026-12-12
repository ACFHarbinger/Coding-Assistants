// Offscreen GUI smoke for the native Crawl screen (#59, #230).
// Locked chips (age, style-artist, character, or locked=true) have no remove
// control. A job chip does, until the viewer is a partner.

#include <QApplication>
#include <QCheckBox>
#include <QFrame>
#include <QLineEdit>
#include <QPushButton>

#include <iostream>
#include <string>

#include "support/isolated_settings.hpp"
#include "screens/crawl/crawl_screen.hpp"
#include "screens/crawl/register.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::crawl::create_crawl_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "crawl", "descriptor id");
  check(std::string(screen->descriptor().group) == "Dataset & Models", "nav group");
  check(screen->widget() != nullptr, "widget exists");

  using namespace rp::dashboard::crawl;
  using rp::dashboard::query_chips::ChipView;
  CrawlWidget widget;
  widget.resize(900, 600);
  widget.show();

  QCheckBox* dry_run = nullptr;
  for (auto* box : widget.findChildren<QCheckBox*>()) {
    if (box->text().contains(QStringLiteral("Dry run"))) dry_run = box;
  }
  check(dry_run && dry_run->isChecked(), "dry-run is the default");

  auto make = [](const char* tag, const char* badge, bool locked, bool removable, const char* reason) {
    ChipView chip;
    chip.tag = tag;
    chip.badge = badge;
    chip.locked = locked;
    chip.removable = removable;
    chip.reason = reason;
    return chip;
  };
  // removable=true on the age chip is a hostile payload; the control must stay hidden.
  widget.set_preview_chips({
      make("age-rule", "age", true, true, "permanent age rule"),
      make("style-rule", "style-artist", true, false, "style rule"),
      make("cast-rule", "character", false, false, "cast rule"),
      make("job-rule", "job", false, true, "transient exclude"),
  });
  TagQueryDraft draft = empty_query_draft();
  draft.exclude = {"job-rule"};
  widget.set_draft(draft);

  QList<QPushButton*> removes = widget.findChildren<QPushButton*>(QStringLiteral("crawl-chip-remove"));
  check(removes.size() == 1, "only the job chip is removable");
  check(removes.size() == 1 && removes[0]->property("chipTag").toString() == QStringLiteral("job-rule"),
        "remove control is the job chip");

  int locked_tips = 0;
  for (auto* frame : widget.findChildren<QFrame*>(QStringLiteral("crawl-chip"))) {
    const QString badge = frame->property("chipBadge").toString();
    if (badge == QLatin1String("age") || badge == QLatin1String("style-artist") ||
        badge == QLatin1String("character")) {
      check(!frame->toolTip().isEmpty(), "locked chip exposes a hover reason");
      ++locked_tips;
    }
  }
  check(locked_tips == 3, "three locked badges are shown");

  if (!removes.isEmpty()) removes[0]->click();
  check(widget.current_draft().exclude.empty(), "job exclude dropped");
  check(widget.findChildren<QPushButton*>(QStringLiteral("crawl-chip-remove")).isEmpty(),
        "no remove control remains");
  int remaining = 0;
  for (auto* frame : widget.findChildren<QFrame*>(QStringLiteral("crawl-chip"))) {
    const QString tag = frame->property("chipTag").toString();
    check(tag != QLatin1String("job-rule"), "job chip left the row");
    if (tag == QLatin1String("age-rule") || tag == QLatin1String("style-rule") ||
        tag == QLatin1String("cast-rule"))
      ++remaining;
  }
  check(remaining == 3, "locked chips stayed");

  draft = empty_query_draft();
  draft.exclude = {"job-rule"};
  widget.set_draft(draft);
  widget.set_role(DashboardRole::Partner);
  check(widget.findChildren<QPushButton*>(QStringLiteral("crawl-chip-remove")).isEmpty(),
        "partner sees no remove control");
  check(dry_run && dry_run->isChecked() && !dry_run->isEnabled(), "partner stays on dry-run");
  bool saw_disabled_edit = false;
  for (auto* edit : widget.findChildren<QLineEdit*>()) {
    if (!edit->isEnabled()) saw_disabled_edit = true;
  }
  check(saw_disabled_edit, "partner editors are read-only");

  widget.show_source_status(
      "danbooru",
      R"({"sources":{"danbooru":{"interval_s":1,"paid_tier":false,"paid_tier_notes":"free tier"}}})");
  widget.show_preview_metrics(
      R"({"filter_pass_rate":0.5,"character_hits":[{"tag":"cast-a","count":2}],
          "samples":[{"image_id":"img1","sha256_prefix":"abcd"}]})");
  auto label_text = [&](const char* name) {
    auto* label = widget.findChild<QLabel*>(QString::fromLatin1(name));
    return label ? label->text() : QString();
  };
  check(label_text("desk-rate") == QStringLiteral("Rate budget: 1 request at a time, at least 1 s apart"),
        "rate budget label");
  check(label_text("desk-paid") == QStringLiteral("Paid tier: off"), "paid tier label");
  auto* paid = widget.findChild<QLabel*>(QStringLiteral("desk-paid"));
  check(paid && paid->toolTip() == QStringLiteral("free tier"), "paid tier note is the tooltip");
  check(label_text("desk-pass") == QStringLiteral("Pass rate: 50%"), "pass rate label");
  check(label_text("desk-hits") == QStringLiteral("Character hits: cast-a 2"), "character hits label");
  check(label_text("desk-samples") == QStringLiteral("Preview samples: img1 abcd"), "samples label");

  if (failures == 0) std::cout << "crawl_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
