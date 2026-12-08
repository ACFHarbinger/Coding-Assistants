#include "screens/curate/curate_screen.hpp"

#include <QApplication>
#include <cassert>
#include <clocale>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::curate;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    CurateWidget w;
    w.set_api_client(&api);
    w.apply_sets_json(R"({"sets":[{"id":"s1","name":"Charlotte Set","created":"2026-11-25","counts":{"inbox":1,"kept":1}}]})");
    assert(w.sets().size() == 1);

    w.apply_art_set_json(R"({
      "id":"s1","name":"Charlotte Set","created":"2026-11-25",
      "counts":{"inbox":1,"kept":1},
      "images":[
        {"name":"a.png","bucket":"inbox","caption":"pose 1","tags":["solo"],"width":512,"height":512,"overseer_rating":4},
        {"name":"b.png","bucket":"kept","caption":"pose 2","tags":["sword"],"width":512,"height":512,"overseer_rating":5}
      ]
    })");
    assert(w.current_set().has_value() && w.current_set()->images.size() == 2);

    w.apply_catalog_images_json(R"({"images":[{"id":"img1","sha256":"abc","review_state":"pending","content_tier":"T1"}]})");
    assert(w.catalog_images().size() == 1);
    return 0;
}
