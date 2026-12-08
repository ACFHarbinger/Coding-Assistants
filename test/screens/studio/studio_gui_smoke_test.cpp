#include "screens/studio/studio_screen.hpp"

#include <QApplication>
#include <cassert>
#include <clocale>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::studio;

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    StudioWidget w;
    w.set_api_client(&api);
    w.apply_workflows_json(R"({"workflows":["character_sheet","bg_pass"]})");
    assert(w.workflows().size() == 2);
    w.apply_boards_json(R"({
      "boards": [
        {"id":"b1","asset_id":"charlotte_01","workflow":"character_sheet","brief":"Portrait","prompt":"clean ink","seed":42,"status":"brief","variants":[{"id":"v1","source":"human","prompt":"clean ink","accepted":true}]}
      ]
    })");
    assert(w.boards().size() == 1);
    return 0;
}
