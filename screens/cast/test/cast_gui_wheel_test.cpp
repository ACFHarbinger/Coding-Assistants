// The mouse wheel over a Cast picker scrolls the page and leaves the value alone. The
// events go in through the window system (QtTest), because only those are handed on to
// the parent when a widget ignores them. Fake server and isolated settings as elsewhere.

#include <QApplication>
#include <QComboBox>
#include <QScrollArea>
#include <QScrollBar>
#include <QTest>
#include <QWindow>

#include <clocale>

#include "cast_fake_server.hpp"
#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::cast;
using cast_test::ApiCallback;
using cast_test::ApiRequest;
using cast_test::FakeServer;
using cast_test::g_failures;

namespace {

// One notch of the wheel with the pointer over `target`; positive `notches` scroll up.
void wheel(QWidget* target, int notches) {
  QWidget* window = target->window();
  QTest::wheelEvent(window->windowHandle(), target->mapTo(window, target->rect().center()),
                    QPoint(0, 120 * notches));
  QApplication::processEvents();
}

QScrollArea* page_of(QWidget* widget) {
  for (QWidget* up = widget->parentWidget(); up; up = up->parentWidget()) {
    if (auto* area = qobject_cast<QScrollArea*>(up)) return area;
  }
  return nullptr;
}

// Focused or not: a picker that was just used must not change under a later scroll.
void check_wheel_scrolls(QComboBox* combo) {
  CHECK(combo != nullptr);
  if (!combo) return;
  QScrollArea* page = page_of(combo);
  CHECK(page && page->verticalScrollBar()->maximum() > 0);
  if (!page) return;
  CHECK(combo->focusPolicy() == Qt::StrongFocus);
  page->ensureWidgetVisible(combo);
  QScrollBar* bar = page->verticalScrollBar();
  bar->setValue(qMin(bar->value(), bar->maximum() - 1));
  QApplication::processEvents();
  const int index = combo->currentIndex();
  const int start = bar->value();
  wheel(combo, -1);
  CHECK(bar->value() > start);
  CHECK(combo->currentIndex() == index);
  combo->setFocus();
  page->ensureWidgetVisible(combo);
  const int scrolled = bar->value();
  wheel(combo, 1);
  CHECK(bar->value() < scrolled);
  CHECK(combo->currentIndex() == index);
}

void test_wheel_scrolls_past_pickers() {
  FakeServer server;
  CastWidget cast;
  cast.set_transport([&server](const ApiRequest& request, ApiCallback done) {
    server.answer(request, done);
  });
  cast.resize(1060, 620);  // the content area of a 1280x720 window
  cast.show_tab(Tab::Overview);
  cast.show();
  cast.reload();
  QApplication::processEvents();
  auto combo = [&cast](const QString& name) -> QComboBox* {
    for (QComboBox* box : cast.findChildren<QComboBox*>()) {
      if (box->accessibleName() == name) return box;
    }
    return nullptr;
  };
  check_wheel_scrolls(combo("Field to count"));

  cast.show_tab(Tab::Designer);
  QApplication::processEvents();
  DesignerView* designer = cast.designer();
  check_wheel_scrolls(combo("build"));  // nothing picked: stays (any)
  CHECK(designer->traits().isEmpty());
  designer->set_trait("stats.bust", "very-large");
  designer->flush_whatif();
  const int asked = server.count("/cast/whatif");
  check_wheel_scrolls(combo("bust"));
  CHECK((designer->traits() == QJsonObject{{"stats.bust", "very-large"}}));
  QTest::qWait(400);  // longer than the what-if delay
  CHECK(server.count("/cast/whatif") == asked);

  QComboBox* category = combo("Category of the card stub");
  CHECK(category != nullptr);
  if (!category) return;
  const QString before = category->currentText();
  wheel(category, -1);
  wheel(category, 1);
  wheel(category, -1);
  CHECK(category->currentText() == before);
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  test_wheel_scrolls_past_pickers();

  if (g_failures) {
    std::cerr << g_failures << " check(s) failed\n";
    return 1;
  }
  std::cout << "cast_gui_wheel_test: all checks passed\n";
  return 0;
}
