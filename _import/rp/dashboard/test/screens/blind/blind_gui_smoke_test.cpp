// Offscreen GUI smoke for the native Blind screen (#230).

#include <QApplication>
#include <QColor>
#include <QComboBox>
#include <QListWidget>
#include <iostream>
#include <string>

#include "support/isolated_settings.hpp"
#include "screens/blind/register.hpp"
#include "screens/blind/blind_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::blind::create_blind_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "blind", "descriptor id");
  auto* widget = dynamic_cast<rp::dashboard::blind::BlindWidget*>(screen->widget());
  check(widget != nullptr, "widget exists");

  if (widget) {
    // Feed deliberately long pack and pair names to guard against horizontal overflow (>1600 px).
    const std::string long_pack(140, 'p');
    const std::string long_pair_a = "pair_01_" + std::string(120, 'a');
    const std::string long_pair_b = "pair_02_" + std::string(120, 'b');
    const std::string long_pair_c = "pair_03_" + std::string(120, 'c');
    widget->set_packs({long_pack, "short-pack"}, long_pack);

    rp::dashboard::blind::PackInfo info;
    info.pack = long_pack;
    info.pairs = {long_pair_a, long_pair_b, long_pair_c};
    info.reviewers.push_back({"overseer", false});
    info.revealed = false;
    widget->set_info(info);
    app.processEvents();

    check(widget->minimumSizeHint().width() < 900,
          "BlindWidget minimumSizeHint().width() stays under 900 px even with long labels");

    // Progress starts at 0 / 3 and navigating unpicked pairs must not fabricate picks.
    check(widget->progress_text() == "Picked 0 / 3 pairs", "initial progress readout is 0 / 3");
    check(widget->current_pair_row() == 0, "starts on row 0");
    check(widget->current_pair_id() == long_pair_a, "current pair id matches raw UserRole id");

    widget->select_next_pair();
    check(widget->current_pair_row() == 1, "Next pair moves to row 1");
    check(widget->current_pair_id() == long_pair_b, "row 1 raw pair id");
    check(widget->picks().empty(), "navigating unpicked pairs does not record spurious picks");
    check(widget->progress_text() == "Picked 0 / 3 pairs", "progress stays 0 / 3 after navigation");

    widget->select_next_pair();
    check(widget->current_pair_row() == 2, "Next pair moves to row 2");
    widget->select_next_pair();
    check(widget->current_pair_row() == 2, "Next pair clamps at last row");

    widget->select_prev_pair();
    check(widget->current_pair_row() == 1, "Prev pair moves back to row 1");
    widget->select_prev_pair();
    check(widget->current_pair_row() == 0, "Prev pair moves back to row 0");
    widget->select_prev_pair();
    check(widget->current_pair_row() == 0, "Prev pair clamps at row 0");

    // Record a pick via set_pick and via UI choice combo, verifying progress and item marker.
    widget->set_pick(long_pair_a, {rp::dashboard::blind::Choice::Left, "clean seam", {}});
    check(widget->progress_text() == "Picked 1 / 3 pairs", "progress updates to 1 / 3 after set_pick");

    auto* pairs_list = widget->findChild<QListWidget*>();
    check(pairs_list != nullptr && pairs_list->count() == 3, "pairs_list has 3 items");
    if (pairs_list && pairs_list->count() == 3) {
      check(pairs_list->item(0)->text().contains(QString::fromUtf8("✓")),
            "picked pair visually marked in pairs_list");
      check(pairs_list->item(0)->data(Qt::UserRole).toString().toStdString() == long_pair_a,
            "raw pair id preserved in Qt::UserRole");
      check(!pairs_list->item(1)->text().contains(QString::fromUtf8("✓")),
            "unpicked pair has no picked mark");
    }

    // Move to row 1 and choose Right via choice combo.
    widget->select_next_pair();
    auto combos = widget->findChildren<QComboBox*>();
    QComboBox* choice_box = nullptr;
    for (auto* cb : combos) {
      if (cb->count() == static_cast<int>(rp::dashboard::blind::kChoices.size()) &&
          cb->itemText(0) == "Left") {
        choice_box = cb;
        break;
      }
    }
    check(choice_box != nullptr, "choice combo found");
    if (choice_box) {
      choice_box->setCurrentIndex(static_cast<int>(rp::dashboard::blind::Choice::Right));
      check(widget->picks().count(long_pair_b) == 1 &&
                widget->picks().at(long_pair_b).choice == rp::dashboard::blind::Choice::Right,
            "choice change records pick under raw UserRole pair id");
      check(widget->progress_text() == "Picked 2 / 3 pairs",
            "progress updates to 2 / 3 after combo pick");
    }
    auto* four = widget->best_of_four();
    check(four != nullptr, "best-of-four tab exists");
    if (four) {
      check(four->displayed_candidate_count() == 0, "best-of-four starts empty");
      rp::dashboard::blind::FourSheet sheet;
      sheet.sheet_id = "123e4567-e89b-12d3-a456-426614174000";
      sheet.set_id = "set-a";
      sheet.reject_reasons = {"anatomy", "detail"};
      four->set_sheet(sheet);
      app.processEvents();
      check(four->displayed_candidate_count() == 4, "best-of-four shows all four candidates");
      check(four->sheet_id().toStdString() == sheet.sheet_id, "best-of-four retains opaque sheet id");
      for (int slot = 1; slot <= 4; ++slot) {
        QPixmap image(24, 24);
        image.fill(QColor(slot * 40, 80, 120));
        four->set_slot_image(slot, image);
      }
      four->trigger_pick(2);
      check(four->last_selected_slot() == 2, "best-of-four candidate pick action");
      four->trigger_pick(0);
      check(four->last_selected_slot() == 0, "best-of-four reject-all action");

      // Queue flow: the next-sheet reply drives the tab, and the recipe form stays hidden.
      check(four->manual_form_hidden(), "best-of-four manual recipe form is hidden by default");
      rp::dashboard::blind::FourNext empty;
      empty.progress = {5, 5};
      four->set_next(empty, "Candidate 2 logged.");
      check(four->displayed_candidate_count() == 0, "finished queue shows no sheet");
      check(four->progress_text() == "Picked 5 / 5 sheets", "finished queue progress");
      check(four->status_text().contains("All 5 sheets are picked"), "finished queue status");
      rp::dashboard::blind::FourNext queued;
      queued.has_sheet = true;
      queued.sheet = sheet;
      queued.sheet.sheet_id = "223e4567-e89b-12d3-a456-426614174000";
      queued.progress = {5, 9};
      four->set_next(queued, "Candidate 2 logged.");
      check(four->displayed_candidate_count() == 4, "next queued sheet shows four candidates");
      check(four->sheet_id().toStdString() == queued.sheet.sheet_id, "next sheet keeps its opaque id");
      check(four->progress_text() == "Picked 5 / 9 sheets", "queue progress shown");
      check(four->status_text().startsWith("Candidate 2 logged."), "pick note is kept");
      check(four->manual_form_hidden(), "recipe form stays hidden while a queued sheet is shown");
      four->set_next(queued);  // same sheet again (Next pressed with no pick): no reload
      check(four->sheet_id().toStdString() == queued.sheet.sheet_id, "same sheet is kept");
    }
  }

  if (failures == 0) std::cout << "blind_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
