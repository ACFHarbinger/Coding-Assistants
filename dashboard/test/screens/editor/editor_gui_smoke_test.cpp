// Offscreen GUI smoke for the native Editor screen (#230).

#include <QApplication>
#include <QComboBox>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/editor/register.hpp"
#include "screens/editor/editor_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::editor::create_editor_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "editor", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");

  // #256 regression: the set combo displays names but every /sets/<key> route
  // (detail, edit, undo) keys by slug. A set whose display name has spaces and
  // capitals must resolve to its slug everywhere, never to the display name.
  rp::dashboard::editor::EditorWidget widget;
  widget.set_sets({{"my-set", "My Set"}, {"caps-and-spaces", "CAPS And Spaces"}});
  const auto combos = widget.findChildren<QComboBox*>();
  check(combos.size() >= 2, "job/set combos exist");
  QComboBox* set_box = combos.size() >= 2 ? combos.at(1) : nullptr;
  if (set_box) {
    check(set_box->count() == 3, "None + two sets");
    check(set_box->itemText(1) == "My Set", "combo shows display name");
    check(set_box->itemData(1).toString() == "my-set", "combo carries slug");
    set_box->setCurrentIndex(1);
    check(widget.current_set_id() == "my-set", "selected set resolves to slug");
    set_box->setCurrentIndex(2);
    check(widget.current_set_id() == "caps-and-spaces", "CAPS set resolves to slug");
    set_box->setCurrentIndex(0);
    check(widget.current_set_id().empty(), "None resolves to empty");
  } else {
    check(false, "set combo found");
  }

  if (failures == 0) std::cout << "editor_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
