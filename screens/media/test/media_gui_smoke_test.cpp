#include "media_screen.hpp"

#include <QApplication>
#include <QKeySequence>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QShortcut>
#include <cassert>
#include <clocale>
#include "dashboard/util/isolated_settings.hpp"

using namespace rp::dashboard::media;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    MediaWidget w;
    w.set_api_client(&api);
    w.apply_roots_json(R"({"roots":[{"id":"concepts","present":true},{"id":"clips","present":true}]})");
    w.apply_unreviewed_json(R"({"counts":{"concepts":2,"clips":0}})");
    w.apply_listing_json(R"({
      "root":"concepts",
      "path":"hero",
      "dirs":["v2"],
      "files":[
        {"name":"pose_1.png","kind":"image","size":1024,"mtime":10,"seen":false,"reviewed":false},
        {"name":"pose_2.png","kind":"image","size":2048,"mtime":20,"seen":true,"reviewed":true}
      ],
      "truncated":false
    })");
    assert(w.listing().dirs.size() == 1);
    assert(w.visible_files().size() == 2);
    assert(w.showing_count_text() == "Showing 2 of 2 files");
    assert(w.empty_state_text().isEmpty());

    QLineEdit* search = nullptr;
    for (auto* edit : w.findChildren<QLineEdit*>()) {
        if (edit->placeholderText().contains("Filter media", Qt::CaseInsensitive)) search = edit;
    }
    assert(search != nullptr && search->isClearButtonEnabled());

    w.set_filters_and_sort("", false, "pose_1", "name_asc");
    assert(w.showing_count_text() == "Showing 1 of 2 files");
    assert(w.empty_state_text().isEmpty());
    search->clear();
    assert(w.current_search_filter().isEmpty());
    assert(w.showing_count_text() == "Showing 2 of 2 files");

    w.set_filters_and_sort("video", false, "", "name_asc");
    assert(w.showing_count_text() == "Showing 0 of 2 files");
    assert(w.empty_state_text().contains("filter"));
    w.set_filters_and_sort("", false, "", "name_asc");

    w.apply_listing_json(R"({
      "root":"concepts",
      "path":"empty",
      "dirs":["later"],
      "files":[],
      "truncated":false
    })");
    assert(w.listing().dirs.size() == 1);
    assert(w.showing_count_text() == "Showing 0 of 0 files");
    assert(w.empty_state_text().contains("no files"));
    assert(w.empty_state_text().contains("Refresh"));

    w.apply_listing_json(R"({
      "root":"concepts",
      "path":"hero/pose_folder_with_a_very_long_name/turnaround/final_export/batch_twelve/delivery_candidate_folder",
      "dirs":[],
      "files":[{"name":"pose_1.png","kind":"image","size":1,"mtime":1,"seen":false,"reviewed":false}],
      "truncated":false
    })");
    assert(w.showing_count_text() == "Showing 1 of 1 files");
    assert(w.path_full_text().contains("delivery_candidate_folder"));
    assert(w.path_text().size() < w.path_full_text().size());
    assert(w.minimumSizeHint().width() < 1100);

    bool found_muted = false;
    for (auto* label : w.findChildren<QLabel*>()) {
        const QString style = label->styleSheet();
        assert(!style.contains("#8f9bb3", Qt::CaseInsensitive));
        assert(!style.contains("#9aa7bd", Qt::CaseInsensitive));
        assert(!style.contains("#7d8aa3", Qt::CaseInsensitive));
        if (label->objectName() == "mutedLabel") found_muted = true;
    }
    assert(found_muted);

    bool has_f5 = false;
    for (auto* shortcut : w.findChildren<QShortcut*>()) {
        if (shortcut->key() == QKeySequence(Qt::Key_F5)) has_f5 = true;
    }
    assert(has_f5);
    bool refresh_tip = false;
    for (auto* button : w.findChildren<QPushButton*>()) {
        if (button->text() == "Refresh" && button->toolTip().contains("F5")) refresh_tip = true;
    }
    assert(refresh_tip);

#if RP_MEDIA_HAS_CORE_SCREEN
    MediaScreen screen;
    bool hinted = false;
    for (const auto& hint : screen.shortcuts()) {
        if (hint.keys == "F5") hinted = true;
    }
    assert(hinted);
#endif
    return 0;
}
