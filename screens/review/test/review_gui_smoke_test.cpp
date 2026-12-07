// Offscreen GUI smoke for the native dashboard Review screen (#219).
// Runs with QT_QPA_PLATFORM=offscreen. It exercises construction, deep-link
// application and the model-facing accessors without a server (the base URL
// points at a closed port; network failures must surface as the error label,
// not a crash). Awaits qt6-base-dev on hosts without Qt 6 Widgets headers.
#include "review_screen.hpp"

#include <QApplication>
#include <QComboBox>
#include <QKeyEvent>
#include <QLabel>
#include <QLayout>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QSlider>

#include <cassert>
#include <iostream>
#include <string>
#include "dashboard/util/isolated_settings.hpp"

#if defined(RP_REVIEW_WITH_PLAYER) && RP_REVIEW_WITH_PLAYER
#include "clip_player_widget.hpp"
#endif

using namespace rp::dashboard::review;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  // closed port: error path only
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
  ReviewWidget widget;
  widget.set_api_client(&api);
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

  assert(widget.position_text() == "0 of 0");
  assert(widget.keyboard_hint_text().contains("K keep"));
  assert(widget.keyboard_hint_text().contains("M maybe"));
  assert(widget.keyboard_hint_text().contains("R reject"));
  assert(widget.keyboard_hint_text().contains("F5 reload"));
  assert(widget.keyboard_hint_text().contains("Esc close"));
  assert(!widget.keyboard_hint_text().contains("J "));
  assert(widget.minimumSizeHint().width() < 1100);
  assert(widget.layout()->minimumSize().width() < 1100);

  bool found_muted = false;
  bool error_wraps = false;
  bool notice_wraps = false;
  bool hint_wraps = false;
  for (auto* label : widget.findChildren<QLabel*>()) {
    const QString sheet = label->styleSheet();
    assert(!sheet.contains("#8f9bb3", Qt::CaseInsensitive));
    assert(!sheet.contains("#9aa7bd", Qt::CaseInsensitive));
    assert(!sheet.contains("#7d8aa3", Qt::CaseInsensitive));
    assert(!sheet.contains("#8a7f70", Qt::CaseInsensitive));
    assert(!sheet.contains("#b0a090", Qt::CaseInsensitive));
    if (label->objectName() == "mutedLabel") {
      found_muted = true;
      assert(label->wordWrap());
    }
    if (sheet.contains("#c0392b")) {
      error_wraps = label->wordWrap();
    }
    if (sheet.contains("#1e8449")) {
      notice_wraps = label->wordWrap();
    }
    if (label->text() == widget.keyboard_hint_text()) hint_wraps = label->wordWrap();
  }
  assert(found_muted);
  assert(error_wraps);
  assert(notice_wraps);
  assert(hint_wraps);

  std::vector<GridItem> items(12);
  for (int i = 0; i < 12; ++i) {
    items[static_cast<size_t>(i)].library = Library::Concepts;
    items[static_cast<size_t>(i)].name = "shot-" + std::to_string(i) + ".png";
    items[static_cast<size_t>(i)].kind = Kind::Image;
    items[static_cast<size_t>(i)].rel = items[static_cast<size_t>(i)].name;
  }
  widget.show_grid_items(items);
  assert(widget.position_text() == "0 of 12");
  widget.open_filtered_index(3);
  assert(widget.position_text() == "3 of 12");
  assert(widget.open_key() == item_key(items[2]));
  assert(widget.minimumSizeHint().width() < 1100);
  assert(widget.layout()->minimumSize().width() < 1100);

  widget.setFocus();
  QKeyEvent right(QEvent::KeyPress, Qt::Key_Right, Qt::NoModifier);
  QApplication::sendEvent(&widget, &right);
  assert(widget.position_text() == "4 of 12");
  QKeyEvent left(QEvent::KeyPress, Qt::Key_Left, Qt::NoModifier);
  QApplication::sendEvent(&widget, &left);
  assert(widget.position_text() == "3 of 12");

  QPlainTextEdit* note = nullptr;
  for (auto* edit : widget.findChildren<QPlainTextEdit*>()) {
    if (!edit->isReadOnly() && edit->isVisible()) {
      note = edit;
      break;
    }
  }
  assert(note != nullptr);
  note->setFocus();
  note->setPlainText(QStringLiteral("keep this note"));
  QKeyEvent esc_note(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(note, &esc_note);
  assert(widget.position_text() == "3 of 12");
  assert(widget.open_key() == item_key(items[2]));
  assert(note->toPlainText() == "keep this note");
  assert(QApplication::focusWidget() != note);

  note->setFocus();
  QKeyEvent keep_note(QEvent::KeyPress, Qt::Key_K, Qt::NoModifier, QStringLiteral("k"));
  QApplication::sendEvent(note, &keep_note);
  QApplication::processEvents();
  assert(widget.open_key() == item_key(items[2]));
  assert(widget.position_text() == "3 of 12");

  QLineEdit* search = nullptr;
  for (auto* edit : widget.findChildren<QLineEdit*>()) {
    if (edit->placeholderText().contains(QStringLiteral("filename"))) {
      search = edit;
      break;
    }
  }
  assert(search != nullptr);
  search->setFocus();
  search->setText(QStringLiteral("shot"));
  QKeyEvent esc_search(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(search, &esc_search);
  assert(search->text() == "shot");
  assert(QApplication::focusWidget() != search);
  assert(widget.position_text() == "3 of 12");

  QComboBox* combo = nullptr;
  for (auto* box : widget.findChildren<QComboBox*>()) {
    if (box->findText(QStringLiteral("All verdicts")) >= 0) {
      combo = box;
      break;
    }
  }
  assert(combo != nullptr);
  combo->setFocus();
  QKeyEvent esc_combo(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(combo, &esc_combo);
  assert(QApplication::focusWidget() != combo);
  assert(widget.open_key() == item_key(items[2]));

  widget.setFocus();
  QKeyEvent esc_close(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&widget, &esc_close);
  assert(widget.open_key().empty());
  assert(widget.position_text() == "0 of 12");

  widget.show_grid_items(items);
  widget.open_filtered_index(3);
  widget.setFocus();
  QKeyEvent keep(QEvent::KeyPress, Qt::Key_K, Qt::NoModifier, QStringLiteral("k"));
  QApplication::sendEvent(&widget, &keep);
  QApplication::processEvents();
  assert(widget.position_text() == "4 of 12");
  widget.setFocus();
  QKeyEvent reject(QEvent::KeyPress, Qt::Key_R, Qt::NoModifier, QStringLiteral("r"));
  QApplication::sendEvent(&widget, &reject);
  QApplication::processEvents();
  assert(widget.position_text() == "5 of 12");

  const int tick = widget.reload_tick();
  search->setFocus();
  const QString search_text = search->text();
  QKeyEvent f5(QEvent::KeyPress, Qt::Key_F5, Qt::NoModifier);
  QApplication::sendEvent(search, &f5);
  assert(widget.reload_tick() == tick + 1);
  assert(search->text() == search_text);
  assert(widget.minimumSizeHint().width() < 1100);
  assert(widget.layout()->minimumSize().width() < 1100);

  // Leave the field, then close, so the later "meta starts hidden" check still holds.
  widget.setFocus();
  QKeyEvent esc_done(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&widget, &esc_done);
  assert(widget.open_key().empty());

#if RP_DASHBOARD_HAS_CORE_SCREEN
  // Shell F5 calls on_activated with no params. That reloads; it does not
  // clear the open item the way apply_nav("#/review") would.
  ReviewScreen screen;
  auto* shell_review = qobject_cast<ReviewWidget*>(screen.widget());
  assert(shell_review != nullptr);
  shell_review->set_api_client(&api);  // closed port, or it would ask the default URL
  shell_review->show_grid_items(items);
  shell_review->open_filtered_index(2);
  const std::string kept_key = shell_review->open_key();
  const int shell_tick = shell_review->reload_tick();
  screen.on_activated(rp::dashboard::NavigationRequest{"review", {}});
  assert(shell_review->reload_tick() == shell_tick + 1);
  assert(shell_review->open_key() == kept_key);
  assert(shell_review->position_text() == "2 of 12");
#endif

  // #224: MetaPanel starts hidden; no clip player exists until a video item is
  // actually opened; compare selection starts empty.
  auto* meta_panel = widget.findChild<QWidget*>(QStringLiteral("meta_panel"));
  assert(meta_panel == nullptr || !meta_panel->isVisible());
  assert(!widget.has_clip_player());
  assert(widget.compare_key().empty());

#if defined(RP_REVIEW_WITH_PLAYER) && RP_REVIEW_WITH_PLAYER
  // The embedded clip player constructs offscreen, honours the take fps and
  // keeps its transport controls.
  ClipPlayerWidget player;
  player.set_take_fps(24);
  player.show();
  assert(player.take_fps() == 24.0);
  player.set_take_fps(0);  // invalid -> web default 16
  assert(player.take_fps() == 16.0);
#endif

  std::cout << "review_gui_smoke_test OK (offscreen)\n";
  return 0;
}
