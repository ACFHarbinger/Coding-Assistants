// What the Cast screen says and shows in the less ordinary states: filtered pairings,
// forms, copied stubs, late replies, theme switches, empty tables and long names.
// Fake server and isolated settings as in cast_gui_smoke_test.cpp.

#include <QApplication>
#include <QClipboard>
#include <QHeaderView>
#include <QPushButton>
#include <QScrollArea>
#include <QScrollBar>
#include <QTabWidget>
#include <QTableWidget>
#include <QTreeWidget>

#include <clocale>
#include <cstdlib>

#include "cast_fake_server.hpp"
#include "dashboard/core/theme.hpp"
#include "dashboard/screens/cast/cast_characters_view.hpp"
#include "dashboard/screens/cast/cast_charts.hpp"
#include "dashboard/screens/cast/cast_designer_view.hpp"
#include "dashboard/screens/cast/cast_health_view.hpp"
#include "dashboard/screens/cast/cast_lookalikes_view.hpp"
#include "dashboard/screens/cast/cast_overview_view.hpp"
#include "dashboard/screens/cast/cast_profile_panel.hpp"
#include "dashboard/screens/cast/cast_relations_view.hpp"
#include "dashboard/screens/cast/cast_screen.hpp"
#include "dashboard/screens/cast/cast_theme.hpp"
#include "dashboard/screens/cast/cast_widgets.hpp"
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::cast;
using cast_test::ApiCallback;
using cast_test::ApiRequest;
using cast_test::edited;
using cast_test::FakeServer;
using cast_test::g_failures;

namespace {

// The screen inside a window that carries the theme the way the shell's does.
struct Shell {
  QWidget window;
  FakeServer server;
  CastWidget* cast = new CastWidget(&window);

  explicit Shell(int width = 1100, int height = 630) {
    theme("velvet");
    window.resize(width, height);
    cast->resize(width, height);
    cast->set_transport([this](const ApiRequest& request, ApiCallback done) {
      server.answer(request, done);
    });
    cast->set_category("all");
    cast->set_include_forms(false);
    cast->show_tab(Tab::Overview);
    window.show();
    QApplication::processEvents();
  }

  void theme(const char* id) {
    window.setProperty("theme_id", QString::fromLatin1(id));
    window.setStyleSheet(
        QString::fromStdString(rp::dashboard::stylesheet_for_theme(id, 1.0)));
    QApplication::processEvents();
  }

  void show(Tab tab) {
    cast->show_tab(tab);
    QApplication::processEvents();
  }

  QPushButton* button(const char* name) {
    auto* out = cast->findChild<QPushButton*>(QString::fromLatin1(name));
    if (!out) qFatal("no button %s", name);
    return out;
  }
};

QString header_text(const QTableWidget* table) {
  QStringList out;
  for (int i = 0; i < table->columnCount(); ++i) out << table->horizontalHeaderItem(i)->text();
  return out.join('|');
}

void test_pairings_across_the_filter() {
  Shell shell;
  shell.server.instead.insert(
      "/cast/view?category=staff&forms=0", edited("view_staff", [](QJsonObject& data) {
        QJsonObject view = data.value("view").toObject();
        QJsonObject romance = view.value("romance").toObject();
        romance["missing_targets"] = QJsonArray{
            QJsonObject{{"from", "cedar"}, {"to", "alder"}, {"gate", "Gate"}},
            QJsonObject{{"from", "dune"}, {"to", "ghost"}, {"gate", QJsonValue()}}};
        view["romance"] = romance;
        data["view"] = view;
      }));
  shell.cast->reload();
  shell.cast->set_category("staff");
  QTableWidget* pairings = shell.cast->relations()->pairings();
  CHECK(pairings->rowCount() == 2);
  if (pairings->rowCount() != 2) return;
  CHECK(pairings->item(0, 1)->text() == "Fixture Alder");
  CHECK(pairings->item(0, 3)->text() == "outside this filter (playable)");
  CHECK(pairings->item(1, 1)->text() == "ghost");
  CHECK(pairings->item(1, 3)->text() == "no card with this id");
  // Both cards do list a partner, so neither is called unpaired.
  const QString note = shell.cast->relations()->graph_note();
  CHECK(!note.contains("Fixture Cedar") && !note.contains("Fixture Dune"));

  shell.server.instead.clear();  // nobody lists anyone: the note names them, with its limit
  shell.cast->reload();
  const QString unpaired = shell.cast->relations()->graph_note();
  CHECK(unpaired.contains("Fixture Cedar") && unpaired.contains("on their own card"));
}

void test_form_is_not_called_decided() {
  Shell shell;
  shell.cast->reload();
  shell.cast->open_character("alder/storm");
  const QString text = shell.cast->characters()->profile()->undecided_text();
  CHECK(!text.contains("Nothing is undecided"));
  CHECK(text.contains("forms") && text.contains("base card"));
}

void test_stub_says_and_copies_its_source() {
  Shell shell;
  shell.cast->reload();
  shell.show(Tab::Designer);
  DesignerView* designer = shell.cast->designer();
  CHECK(!shell.button("cast_copy_suggestion")->isEnabled());
  designer->request_suggestions();
  designer->reroll();
  designer->set_traits({});
  designer->set_trait("stats.hair_colour", "red");
  shell.button("cast_copy_stub")->click();
  const QJsonObject picked{{"stats.hair_colour", "red"}};
  CHECK(shell.server.last_body("/cast/stub").value("traits").toObject() == picked);
  CHECK(designer->status().contains("1 picked trait"));

  QTreeWidget* tree = designer->suggestion_tree();
  tree->setCurrentItem(tree->topLevelItem(1));
  shell.button("cast_copy_suggestion")->click();
  const QJsonObject sent = shell.server.last_body("/cast/stub").value("traits").toObject();
  CHECK(sent != picked && sent.size() > 5);
  CHECK(designer->status().contains("suggestion 2"));
}

void test_stub_names_what_it_leaves_out() {
  Shell shell;
  std::string footer;
  shell.cast->set_status_callback([&footer](const std::string& text) { footer = text; });
  shell.server.instead.insert("/cast/stub", cast_test::fixture("stub_picked"));
  shell.server.instead.insert("/cast/suggest", edited("suggest", [](QJsonObject& data) {
    QJsonArray suggestions = data.value("suggestions").toArray();
    suggestions[0] = QJsonObject{
        {"score", 1.0}, {"traits", QJsonObject{{"stats.build", "slim"}, {"wing", "command"}}}};
    data["suggestions"] = suggestions;
  }));
  shell.cast->reload();
  shell.show(Tab::Designer);
  DesignerView* designer = shell.cast->designer();
  designer->set_trait("squad", 1);
  designer->set_trait("wing", "command");
  designer->set_trait("stats.build", "slim");
  shell.button("cast_copy_stub")->click();
  CHECK(designer->status().contains("1 of the 3 picked traits"));
  CHECK(designer->status().endsWith("leaves out: squad, wing."));
  CHECK(footer == "Cast: card stub copied without squad, wing");

  designer->set_trait("stats.build", QJsonValue());
  shell.button("cast_copy_stub")->click();
  CHECK(designer->status().contains("stub of a blank card to the clipboard"));
  CHECK(designer->status().endsWith("leaves out: squad, wing."));

  designer->request_suggestions();
  shell.button("cast_copy_suggestion")->click();
  CHECK(designer->status().contains("suggestion 1"));
  CHECK(designer->status().endsWith("leaves out: wing."));

  designer->set_traits({});
  shell.button("cast_copy_stub")->click();
  CHECK(designer->status().contains("no trait is picked"));
  CHECK(footer == "Cast: card stub copied");
}

// The shell's footer does not wrap, so a long path or server message would widen the window.
void test_footer_stays_short() {
  Shell shell(1060, 620);
  std::string footer;
  shell.cast->set_status_callback([&footer](const std::string& text) { footer = text; });
  const QString path =
      "/made-up/" + QString("a-rather-deep-folder/").repeated(12) + "character_stats.html";
  shell.server.instead.insert("/cast/html", edited("html", [&path](QJsonObject& data) {
    data["path"] = path;
  }));
  shell.cast->reload();
  shell.show(Tab::Designer);
  const int narrowest = shell.cast->minimumSizeHint().width();
  shell.cast->set_opener([](const QString&) { return true; });
  shell.cast->open_html_explorer();
  QApplication::processEvents();
  CHECK(footer == "Cast: Opened character_stats.html");
  CHECK(shell.cast->designer()->status() == "Opened " + path);
  CHECK(shell.cast->minimumSizeHint().width() == narrowest);
  shell.cast->set_opener([](const QString&) { return false; });
  shell.cast->open_html_explorer();
  CHECK(footer == "Cast: Wrote character_stats.html, but could not open it.");
  CHECK(shell.cast->designer()->status().contains(path));

  shell.server.fail_status = 503;
  shell.server.fail_body = cast_test::fixture("error_missing_dependency");
  shell.cast->open_html_explorer();
  CHECK(footer.find('/') == std::string::npos && footer.size() < 60);
  CHECK(shell.cast->designer()->status().contains("/"));  // the interpreter it names
}

void test_late_whatif_after_clearing() {
  Shell shell;
  shell.cast->reload();
  shell.show(Tab::Designer);
  DesignerView* designer = shell.cast->designer();
  shell.server.hold = "/cast/whatif";
  designer->set_trait("stats.hair_colour", "silver");
  designer->flush_whatif();
  designer->set_traits({});
  designer->flush_whatif();
  shell.server.release();
  CHECK(designer->whatif_summary() == "Pick a trait to see its effect.");
  CHECK(designer->neighbours()->rowCount() == 0);
}

void test_a_change_too_small_to_show() {
  Shell shell;
  shell.server.instead.insert("/cast/whatif", edited("whatif", [](QJsonObject& data) {
                                data["total_gain"] = -0.001;
                              }));
  shell.cast->reload();
  shell.show(Tab::Designer);
  shell.cast->designer()->set_trait("stats.hair_colour", "silver");
  shell.cast->designer()->flush_whatif();
  CHECK(shell.cast->designer()->whatif_summary().startsWith("Diversity +0.00."));
}

void test_palette_words_get_swatches() {
  Shell shell;
  shell.server.instead.insert(
      "/cast/view?category=all&forms=0", edited("view_all", [](QJsonObject& data) {
        QJsonObject view = data.value("view").toObject();
        view["design_next"] = QJsonObject{
            {"take", QJsonArray{QJsonObject{{"path", "stats.palette_main"},
                                            {"values", QJsonArray{"gold"}},
                                            {"gain", 0.2}}}},
            {"avoid", QJsonArray{QJsonObject{{"path", "stats.palette_accent"},
                                             {"value", "black"},
                                             {"count", 3},
                                             {"share", 0.6}}}}};
        data["view"] = view;
      }));
  shell.cast->reload();
  CHECK(!shell.cast->overview()->take()->item(0, 2)->icon().isNull());
  CHECK(!shell.cast->overview()->avoid()->item(0, 1)->icon().isNull());
}

void test_profile_starts_at_the_top() {
  Shell shell(1100, 500);
  shell.cast->reload();
  shell.cast->open_character("alder");
  QApplication::processEvents();
  QScrollBar* bar = shell.cast->characters()->profile()->scroll()->verticalScrollBar();
  CHECK(bar->maximum() > 0);
  bar->setValue(bar->maximum());
  shell.cast->reload();  // the same character keeps the place
  QApplication::processEvents();
  CHECK(bar->value() > 0);
  shell.cast->open_character("alder/storm");
  QApplication::processEvents();
  CHECK(bar->value() == 0);
}

void test_theme_switch_recolours_items() {
  Shell shell;
  shell.cast->reload();
  shell.cast->select_character("alder");
  const QTableWidget* locks = shell.cast->health()->locks();
  const QTableWidget* faces = shell.cast->health()->expressions();
  auto have = [faces]() {
    for (int column = 1; column < faces->columnCount(); ++column) {
      if (faces->item(0, column)->text() == "yes") return faces->item(0, column);
    }
    return static_cast<QTableWidgetItem*>(nullptr);
  };
  const auto& velvet = rp::dashboard::palette_for("velvet");
  const auto& parchment = rp::dashboard::palette_for("parchment");
  CHECK(locks->item(0, 1)->foreground().color() == QColor(velvet.ok));
  CHECK(have() && have()->foreground().color() == QColor(velvet.ok));
  shell.theme("parchment");
  CHECK(locks->item(0, 1)->foreground().color() == QColor(parchment.ok));
  CHECK(have() && have()->foreground().color() == QColor(parchment.ok));
  CHECK(locks->item(0, 0)->background().color() ==
        selection_tint(theme_colors(shell.cast)));
}

// The wrapped column is on screen, wide enough to read, without scrolling sideways.
void check_last_column_shows(QTableWidget* table, int line) {
  const int last = table->columnCount() - 1;
  const int end = table->columnViewportPosition(last) + table->columnWidth(last);
  cast_test::check(table->rowCount() > 0, "table has rows", line);
  cast_test::check(table->columnWidth(last) >= 140, "last column is readable", line);
  cast_test::check(end <= table->viewport()->width(), "last column is on screen", line);
}

void test_long_text_fits_at_720() {
  Shell shell(1060, 620);
  shell.server.long_names = true;
  shell.cast->reload();
  shell.show(Tab::Lookalikes);
  QTableWidget* pairs = shell.cast->lookalikes()->pairs();
  check_last_column_shows(pairs, __LINE__);
  shell.cast->set_include_forms(true);
  QApplication::processEvents();
  check_last_column_shows(pairs, __LINE__);
  shell.cast->set_include_forms(false);

  shell.cast->open_character("alder");
  QApplication::processEvents();
  check_last_column_shows(shell.cast->characters()->profile()->neighbours(), __LINE__);

  shell.show(Tab::Designer);
  shell.cast->designer()->set_trait("stats.hair_colour", "silver");
  shell.cast->designer()->flush_whatif();
  QApplication::processEvents();
  check_last_column_shows(shell.cast->designer()->neighbours(), __LINE__);

  CHECK(!header_text(pairs).contains("Share a"));
  CHECK(!header_text(shell.cast->characters()->profile()->neighbours()).contains("Share a"));
}

void test_names_in_charts_are_whole() {
  Shell shell(1760, 960);  // the content area of a 1920x1080 window
  shell.server.long_names = true;
  shell.cast->reload();
  shell.cast->select_character("alder");
  QFont bold = shell.cast->font();
  bold.setBold(true);
  shell.show(Tab::Relations);
  GraphChart* graph = shell.cast->relations()->graph();
  QFont graph_bold = graph->font();
  graph_bold.setBold(true);
  CHECK(graph->label_room() >=
        QFontMetrics(graph_bold).horizontalAdvance("Fixture Alder Wintergreen"));
  shell.show(Tab::Lookalikes);
  MatrixChart* matrix = shell.cast->lookalikes()->matrix();
  QFont matrix_bold = matrix->font();
  matrix_bold.setBold(true);
  CHECK(matrix->label_width() - 6 >=
        QFontMetrics(matrix_bold).horizontalAdvance("Fixture Alder Wintergreen"));
}

void test_matrix_scale() {
  Shell shell;
  shell.cast->reload();
  shell.show(Tab::Lookalikes);
  for (auto* tabs : shell.cast->lookalikes()->findChildren<QTabWidget*>()) tabs->setCurrentIndex(1);
  QApplication::processEvents();
  MatrixChart* matrix = shell.cast->lookalikes()->matrix();
  const Colors colors = theme_colors(matrix);
  const QImage image = matrix->grab().toImage();
  // Corner pixel of the cell for two characters, clear of the number in the middle.
  auto fill = [&](const QString& a, const QString& b) {
    for (const Mark& mark : matrix->marks()) {
      if (mark.column >= 0 && mark.ids == QStringList{a, b}) {
        return image.pixelColor(mark.hit.topLeft().toPoint() + QPoint(2, 2));
      }
    }
    return QColor();
  };
  CHECK(fill("alder", "birch") == colors.accent);   // the highest score here
  CHECK(fill("alder", "dune") != colors.surface);   // 0.00 is still not an empty cell
  for (const Mark& mark : matrix->marks()) {
    if (mark.column >= 0) CHECK(mark.hit.width() >= 22);  // room for the number
  }
  MatrixKey* key = shell.cast->lookalikes()->key();
  CHECK(key->isVisible() && key->text().contains("0.89"));

  // An empty cell says why: forms of one character are never compared.
  shell.cast->set_include_forms(true);
  auto tip = [matrix](const QString& a, const QString& b) {
    for (const Mark& mark : matrix->marks()) {
      if (mark.column >= 0 && mark.ids == QStringList{a, b}) return mark.tip;
    }
    return QString();
  };
  CHECK(tip("alder", "alder/storm").endsWith("not compared: the same character"));
  CHECK(tip("ember/second", "ember").endsWith("not compared: the same character"));
  CHECK(tip("alder/storm", "cedar").endsWith("not compared: too much is undecided"));
}

void test_empty_tables_say_so() {
  Shell shell;
  shell.server.instead.insert("/cast/profile?id=alder",
                              edited("profile_alder", [](QJsonObject& data) {
                                data["neighbours"] = QJsonArray();
                                data["issues"] = QJsonArray();
                                QJsonObject card = data.value("card").toObject();
                                card["romance"] = QJsonObject();
                                data["card"] = card;
                              }));
  shell.server.instead.insert("/cast/health", edited("health", [](QJsonObject& data) {
                                data["issues"] = QJsonArray();
                              }));
  shell.server.instead.insert("/cast/whatif", edited("whatif", [](QJsonObject& data) {
                                data["neighbours"] = QJsonArray();
                              }));
  shell.cast->reload();
  shell.cast->open_character("alder");
  ProfilePanel* profile = shell.cast->characters()->profile();
  CHECK(!empty_note(profile->neighbours()).isEmpty());
  CHECK(!empty_note(profile->pairs()).isEmpty());
  CHECK(!empty_note(profile->issues()).isEmpty());
  CHECK(empty_note(profile->traits()).isEmpty());
  CHECK(empty_note(shell.cast->health()->issues()) == "No errors or warnings.");
  CHECK(empty_note(shell.cast->health()->locks()).isEmpty());  // it has rows
  shell.show(Tab::Designer);
  shell.cast->designer()->set_trait("stats.hair_colour", "silver");
  shell.cast->designer()->flush_whatif();
  CHECK(!empty_note(shell.cast->designer()->neighbours()).isEmpty());

  shell.cast->health()->show_message("The server failed");
  CHECK(empty_note(shell.cast->health()->issues()).isEmpty());
}

void test_footer_after_recovery() {
  Shell shell;
  std::string footer;
  shell.cast->set_status_callback([&footer](const std::string& text) { footer = text; });
  shell.server.fail_status = 503;
  shell.server.fail_body = cast_test::fixture("error_missing_dependency");
  shell.cast->reload();
  const std::string failed = footer;
  CHECK(!failed.empty());
  shell.server.fail_status = -1;
  shell.cast->reload();
  CHECK(footer != failed && footer.find("loaded") != std::string::npos);
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  test_pairings_across_the_filter();
  test_form_is_not_called_decided();
  test_stub_says_and_copies_its_source();
  test_stub_names_what_it_leaves_out();
  test_footer_stays_short();
  test_late_whatif_after_clearing();
  test_a_change_too_small_to_show();
  test_palette_words_get_swatches();
  test_profile_starts_at_the_top();
  test_theme_switch_recolours_items();
  test_long_text_fits_at_720();
  test_names_in_charts_are_whole();
  test_matrix_scale();
  test_empty_tables_say_so();
  test_footer_after_recovery();

  if (g_failures) {
    std::cerr << g_failures << " check(s) failed\n";
    return 1;
  }
  std::cout << "cast_gui_states_test: all checks passed\n";
  return 0;
}
