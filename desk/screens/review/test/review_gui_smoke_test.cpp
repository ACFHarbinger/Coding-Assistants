// Offscreen GUI smoke for the native desk Review screen (#219).
// Runs with QT_QPA_PLATFORM=offscreen. It exercises construction, deep-link
// application and the model-facing accessors without a server (the base URL
// points at a closed port; network failures must surface as the error label,
// not a crash). Awaits qt6-base-dev on hosts without Qt 6 Widgets headers.
#include "review_screen.hpp"

#include <QApplication>
#include <QKeyEvent>
#include <QSlider>

#include <cassert>
#include <iostream>

using namespace rp::desk::review;

int main(int argc, char** argv) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  ReviewWidget widget;
  widget.set_base_url(QStringLiteral("http://127.0.0.1:1"));  // closed port: error path only
  widget.resize(1280, 800);
  widget.show();

  widget.apply_nav_string("#/review?library=concepts&dir=a/b&unreviewed=1");
  assert(widget.current_library() == Library::Concepts);
  assert(widget.current_dir() == "a/b");
  assert(widget.filtered_items().empty());
  assert(widget.open_key().empty());

  // Type-tab switch follows the web default-library jumps.
  widget.apply_nav_string("#/review?library=clips&type=image");
  // (library stays clips until the user confirms; apply_nav only sets what's present)

  // Thumbnail slider clamps to the model bounds.
  widget.findChild<QSlider*>()->setValue(99999);
  assert(widget.thumb_px() == kThumbMax);
  widget.findChild<QSlider*>()->setValue(1);
  assert(widget.thumb_px() == kThumbMin);

  // Keyboard review flow: Esc with nothing open is a no-op, arrows navigate only
  // when an item is open (covered by review_core_test); here we only ensure the
  // widget accepts focus for the flow and does not crash on key events.
  widget.setFocus();
  QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&widget, &esc);
  assert(widget.open_key().empty());

  std::cout << "review_gui_smoke_test OK (offscreen)\n";
  return 0;
}
