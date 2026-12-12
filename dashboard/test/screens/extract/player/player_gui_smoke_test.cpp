// Offscreen Qt 6 GUI smoke test for ExtractPlayerWidget (#217).
// Run with QT_QPA_PLATFORM=offscreen once qt6-base-dev is installed.

#include <QApplication>

#include <cassert>
#include <cstdlib>
#include <iostream>
#include "support/isolated_settings.hpp"

#include "screens/extract/player/extract_player_widget.hpp"

using namespace rp::dashboard::extract;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  ExtractPlayerWidget player;
  player.resize(1024, 680);

  // Open two tabs and verify tab switching & last-tab refusal.
  player.open_video("/tmp/smoke_video_a.mkv", true);
  expect(player.video_tabs()->count() == 1, "1 tab after first open");

  QString last_status;
  QObject::connect(&player, &ExtractPlayerWidget::status_message,
                   [&](const QString& m) { last_status = m; });
  player.close_tab(0);
  expect(player.video_tabs()->count() == 1, "refused closing last tab");
  expect(last_status == "Cannot close the last active video.", "exact refusal message");

  player.open_video("/tmp/smoke_video_b.mkv", true);
  expect(player.video_tabs()->count() == 2, "2 tabs open");

  // Range + cuts + tags + playback loop. Loop A/B must show set times the same
  // way Start/End do, and must not be a bare "A"/"B" next to extraction range.
  player.seek_to_ms(1000, true);
  player.set_range_start_here();
  player.set_ab_a_here();
  player.seek_to_ms(4000, true);
  player.set_range_end_here();
  player.set_ab_b_here();
  expect(player.session().has_valid_range(), "valid range set");
  expect(player.range_start_button_text().startsWith("Start ["), "extraction Start shows time");
  expect(player.range_end_button_text().startsWith("End ["), "extraction End shows time");
  expect(player.ab_a_button_text().startsWith("Loop A ["), "playback loop A shows time");
  expect(player.ab_b_button_text().startsWith("Loop B ["), "playback loop B shows time");
  expect(player.ab_a_button_text() != QStringLiteral("A"), "loop A is not a bare A");
  expect(player.session().active()->ab_loop.is_active(), "playback loop active after A and B");
  player.add_cut_from_range();
  expect(player.session().active()->cuts.size() == 1, "cut added from range");
  player.add_tag_here("Key Pose");
  expect(player.session().active()->tags.size() == 1, "tag added");

  const QString json = player.save_session_json();
  ExtractPlayerWidget player2;
  expect(player2.restore_session_json(json), "restore_session_json succeeded");
  expect(player2.video_tabs()->count() == 2, "restored 2 tabs");

  std::cout << "extract_player_gui_smoke: ALL PASS\n";
  return 0;
}
